"""The individual studies: decomposition, sensitivity, refinement payoff,
calibration weights, convergence.

Each function takes the config and returns a tidy DataFrame.  None of them
mutate global state, and every one that draws randomness takes its seed from
the config so a rerun reproduces byte-identical tables.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from dataclasses import replace
from scipy.optimize import nnls
from SALib.analyze import sobol as sobol_analyze
from SALib.sample import sobol as sobol_sample

from harness import (BOX_KEYS, BRIDGES, TERMS, TERM_LABEL, baseline_params,
                     decay_from_pnl, decay_metrics, params_from_box,
                     simulate_decay, simulate_metrics, simulate_pnl, term_values)
from xchain_risk.model import risk


# Physically admissible floors.  Widening a box must not generate parameters
# the model rejects: T2_over_T < 1 would violate the paper's T2 >= T constraint
# (model.validate), and negative volatility/depth/hazard/probability are
# meaningless.  Widening is therefore one-sided where a floor binds.
FLOOR = {"T": 0.1, "T2_over_T": 1.0, "sigma1": 0.0, "sigma2": 0.0,
         "depth_ratio": 0.0, "tau": 0.0, "p_e": 0.0, "l1": 0.0, "l2": 0.0, "l3": 0.0}
CEIL = {"p_e": 1.0}


def _problem(cfg: dict, scale: float = 1.0) -> dict:
    """SALib problem; ``scale`` shrinks/widens every range about its midpoint,
    clamped to the physically admissible domain (see FLOOR/CEIL)."""
    bounds = []
    for k in BOX_KEYS:
        lo, hi = cfg["box"][k]
        mid, half = (lo + hi) / 2.0, (hi - lo) / 2.0 * scale
        b_lo, b_hi = mid - half, mid + half
        b_lo = max(b_lo, FLOOR.get(k, -np.inf))
        b_hi = min(b_hi, CEIL.get(k, np.inf))
        if b_hi <= b_lo:                       # degenerate after clamping
            b_hi = b_lo + max(1e-9, abs(b_lo) * 1e-6)
        bounds.append([b_lo, b_hi])
    return {"num_vars": len(BOX_KEYS), "names": list(BOX_KEYS), "bounds": bounds}


# --- 1. where the risk sits at the baseline --------------------------------

def decomposition(cfg: dict) -> pd.DataFrame:
    """Each published term's value and share of R at the paper's baseline."""
    p = baseline_params(cfg["baseline"])
    tv = term_values(p)
    rows = [{"term": t, "latex": TERM_LABEL[t], "value": tv[t],
             "share_of_R": tv[t] / tv["R"],
             "group": "R_C" if t.endswith("_C") else "R_CC"} for t in TERMS]
    df = pd.DataFrame(rows).sort_values("share_of_R", ascending=False)
    df["cumulative_share"] = df["share_of_R"].cumsum()
    return df.reset_index(drop=True)


def term_variance(cfg: dict, n: int = 4096) -> pd.DataFrame:
    """How much each term varies across the box - a term that never moves
    cannot be a driver of risk however large its mean."""
    rng = np.random.default_rng(cfg["study"]["seed"])
    pr = _problem(cfg)
    lo = np.array([b[0] for b in pr["bounds"]])
    hi = np.array([b[1] for b in pr["bounds"]])
    X = lo + rng.random((n, len(BOX_KEYS))) * (hi - lo)
    vals = np.array([[term_values(params_from_box(x, cfg["baseline"]))[t]
                      for t in TERMS] for x in X])
    tot = vals.sum(axis=1)
    return pd.DataFrame({
        "term": TERMS,
        "latex": [TERM_LABEL[t] for t in TERMS],
        "mean": vals.mean(axis=0),
        "sd": vals.std(axis=0),
        "share_of_mean_R": vals.mean(axis=0) / tot.mean(),
        "share_of_var_R": [np.cov(vals[:, i], tot)[0, 1] / np.var(tot)
                           for i in range(len(TERMS))],
    }).sort_values("share_of_var_R", ascending=False).reset_index(drop=True)


# --- 2. global sensitivity --------------------------------------------------

def sobol_indices(cfg: dict, scale: float = 1.0, label: str = "nominal") -> pd.DataFrame:
    pr = _problem(cfg, scale)
    X = sobol_sample.sample(pr, cfg["sobol"]["n_base"],
                            calc_second_order=cfg["sobol"]["calc_second_order"],
                            seed=cfg["study"]["seed"])
    Y = np.array([term_values(params_from_box(x, cfg["baseline"]))["R"] for x in X])
    Si = sobol_analyze.analyze(pr, Y, calc_second_order=cfg["sobol"]["calc_second_order"],
                               seed=cfg["study"]["seed"], print_to_console=False)
    df = pd.DataFrame({
        "parameter": pr["names"],
        "box_low": [b[0] for b in pr["bounds"]],
        "box_high": [b[1] for b in pr["bounds"]],
        "S1": Si["S1"], "S1_conf": Si["S1_conf"],
        "ST": Si["ST"], "ST_conf": Si["ST_conf"],
    })
    df["interaction_share"] = df["ST"] - df["S1"]
    df["box"] = label
    df["kind"] = ["calibration" if k.startswith("l") else "physical" for k in df["parameter"]]
    return df.sort_values("ST", ascending=False).reset_index(drop=True)


def local_elasticity(cfg: dict, rel: float = 0.05) -> pd.DataFrame:
    """d log R / d log x at the baseline, by central difference."""
    base = cfg["baseline"]
    p0 = baseline_params(base)
    R0 = term_values(p0)["R"]
    mid = {k: (cfg["box"][k][0] + cfg["box"][k][1]) / 2 for k in BOX_KEYS}
    x0 = np.array([base["T"], base["T2"] / base["T"], base["sigma"], base["sigma"],
                   base["depth_ratio"], base["tau"], base["p_e"],
                   base["l1"], base["l2"], base["l3"]])
    rows = []
    for i, k in enumerate(BOX_KEYS):
        if x0[i] == 0:
            rows.append({"parameter": k, "baseline_value": 0.0, "elasticity": np.nan})
            continue
        up, dn = x0.copy(), x0.copy()
        up[i] *= (1 + rel); dn[i] *= (1 - rel)
        Ru = term_values(params_from_box(up, base))["R"]
        Rd = term_values(params_from_box(dn, base))["R"]
        rows.append({"parameter": k, "baseline_value": x0[i],
                     "elasticity": (Ru - Rd) / (2 * rel * R0)})
    return pd.DataFrame(rows).sort_values("elasticity", key=abs, ascending=False).reset_index(drop=True)


# --- 3. refinement payoff ---------------------------------------------------

def _refined_R(p, kind: str) -> float:
    """R with exactly one term replaced by its refined counterpart."""
    r = risk(p)
    R = r.R
    if kind == "drift_diffusive":
        p2 = replace(p, vol_time_exp=0.5)
        r2 = risk(p2)
        return R - (r.price_C + r.price_CC) + (r2.price_C + r2.price_CC)
    if kind == "competition_exact":
        exact = p.l3 * (1.0 - np.exp(-p.tau * p.T))
        return R - r.competition_C + exact
    if kind == "atomicity_single":
        return R - r.atomicity_CC + p.p_e
    raise ValueError(kind)


def refinement_payoff(cfg: dict, n_points: int = 120) -> pd.DataFrame:
    """For each candidate refinement: how much closer to simulated outcomes.

    Agreement is measured as R^2 of the analytic decay against the simulated
    decay across ``n_points`` draws from the box.  The payoff is the gain in
    R^2 from refining that one term, everything else held as published.
    """
    rng = np.random.default_rng(cfg["study"]["seed"] + 1)
    pr = _problem(cfg)
    lo = np.array([b[0] for b in pr["bounds"]])
    hi = np.array([b[1] for b in pr["bounds"]])
    X = lo + rng.random((n_points, len(BOX_KEYS))) * (hi - lo)

    sim = {b: [] for b in BRIDGES}
    pub, ref = [], {k: [] for k in cfg["refinements"]}
    for i, x in enumerate(X):
        p = params_from_box(x, cfg["baseline"])
        m = simulate_metrics(p, cfg, seed=cfg["study"]["seed"] + 1000 + i)
        for b in BRIDGES:
            sim[b].append(m[b])
        pub.append(risk(p).R)
        for k in cfg["refinements"]:
            ref[k].append(_refined_R(p, k))

    def agreement(pred, y):
        pred, y = np.asarray(pred), np.asarray(y)
        sl, ic = np.polyfit(pred, y, 1)
        r2 = np.corrcoef(pred, y)[0, 1] ** 2
        return r2, sl, ic, float(np.mean(np.abs(pred - y))), float(np.mean(pred - y))

    rows = []
    for b in BRIDGES:
        y = np.asarray(sim[b])
        r2p, slp, icp, maep, biasp = agreement(pub, y)
        rows.append({"bridge": b, "variant": "published", "term_refined": "-",
                     "rationale": "as published", "R2_vs_simulation": r2p,
                     "slope": slp, "intercept": icp, "MAE": maep,
                     "mean_bias": biasp, "delta_R2": 0.0, "MAE_reduction": 0.0})
        for k, spec in cfg["refinements"].items():
            r2, sl, ic, mae, bias = agreement(ref[k], y)
            rows.append({"bridge": b, "variant": k, "term_refined": spec["term"],
                         "rationale": spec["rationale"], "R2_vs_simulation": r2,
                         "slope": sl, "intercept": ic, "MAE": mae, "mean_bias": bias,
                         "delta_R2": r2 - r2p, "MAE_reduction": maep - mae})
    df = pd.DataFrame(rows)
    df["payoff_rank"] = df.groupby("bridge")["delta_R2"].rank(ascending=False).astype(int)
    return df.sort_values(["bridge", "payoff_rank"]).reset_index(drop=True)


def ablation(cfg: dict, n_points: int = 120) -> pd.DataFrame:
    """Switch each term off in formula and simulator alike, and compare what the
    formula stops charging with what the simulation stops paying.

    Reported under every bridge (see harness.decay_metrics).  Under the
    expected-value bridge the simulated cost of a zero-mean volatility term is
    ~0 by construction, so its ratio is meaningless -- flagged, not hidden.
    """
    rng = np.random.default_rng(cfg["study"]["seed"] + 2)
    pr = _problem(cfg)
    lo = np.array([b[0] for b in pr["bounds"]])
    hi = np.array([b[1] for b in pr["bounds"]])
    X = lo + rng.random((n_points, len(BOX_KEYS))) * (hi - lo)

    # Simulator switches: the parameter that removes the mechanism the term prices.
    OFF = {"price_C": {"sigma": 0.0}, "price_CC": {"sigma": 0.0},
           "slippage_C": {"depth_ratio": 0.0}, "competition_C": {"tau": 0.0},
           "competition_CC": {"tau": 0.0}, "atomicity_CC": {"p_e": 0.0}}
    rows = []
    for t in TERMS:
        fa = []
        cost = {b: [] for b in BRIDGES}
        for i, x in enumerate(X):
            p = params_from_box(x, cfg["baseline"])
            sd = cfg["study"]["seed"] + 2000 + i
            kw = dict(OFF[t])
            if "sigma" in kw:
                kw["sigma"] = [0.0] * (p.K1 + p.K2)
            p_off = replace(p, **kw)
            m_on = simulate_metrics(p, cfg, seed=sd)
            m_off = simulate_metrics(p_off, cfg, seed=sd)
            fa.append(getattr(risk(p), t))
            for b in BRIDGES:
                cost[b].append(m_on[b] - m_off[b])
        fa = np.asarray(fa)
        row = {"term": t, "latex": TERM_LABEL[t],
               "formula_charge_mean": fa.mean(), "n_points": n_points}
        blind = []
        for b in BRIDGES:
            c = np.asarray(cost[b])
            # A bridge is BLIND to a term when switching the mechanism off barely
            # moves it relative to what the formula charges.  The test must be
            # relative: an absolute floor calls a 1e-5 response "real" and emits
            # a meaningless ratio of ~1e4.
            degenerate = abs(c.mean()) < 0.01 * abs(fa.mean())
            row[f"simcost_{b}"] = c.mean()
            row[f"ratio_{b}"] = np.nan if degenerate else fa.mean() / c.mean()
            row[f"corr_{b}"] = np.nan if degenerate else float(np.corrcoef(fa, c)[0, 1])
            if degenerate:
                blind.append(b)
        row["blind_bridges"] = ",".join(blind) if blind else ""
        # The bridge that can actually see this term: first non-blind one.
        visible = [b for b in BRIDGES if b not in blind]
        row["informative_bridge"] = visible[0] if visible else ""
        row["ratio_informative"] = row[f"ratio_{visible[0]}"] if visible else np.nan
        rows.append(row)
    return pd.DataFrame(rows).sort_values("ratio_risk_adj", ascending=False).reset_index(drop=True)


# --- 4. outcome-matching calibration weights --------------------------------

# The disjoint term groups each weight multiplies.  2*p_e carries no lambda.
LAMBDA_GROUP = {
    "l1": ["price_C", "price_CC"],
    "l2": ["slippage_C"],
    "l3": ["competition_C", "competition_CC"],
}
LAMBDA_NAME = {"l1": "lambda_1 (price drift)", "l2": "lambda_2 (slippage)",
               "l3": "lambda_3 (competition)"}


def R_PAPER(cfg: dict) -> float:
    """R at the paper's baseline with all weights at their published value 1."""
    return risk(baseline_params(cfg["baseline"])).R


def lambda_sensitivity(cfg: dict, n_grid: int = 7) -> pd.DataFrame:
    """How R responds to each calibration weight, and hence to the group of
    risk factors that weight controls.

    R is linear in each lambda, so d R / d lambda_j is exactly the sum of the
    terms that lambda weights, and the elasticity

        (d R / R) / (d lambda_j / lambda_j) = lambda_j * G_j / R

    is exactly that group's share of R.  Sweeping a lambda therefore reads out
    the sensitivity of R to the whole family of parameters behind it, which is
    what the weights are for: they are not quantities to be estimated, they are
    dials that say how much each risk family counts.
    """
    base = cfg["baseline"]
    rows = []
    for lam, terms in LAMBDA_GROUP.items():
        lo, hi = cfg["box"][lam]
        for v in np.linspace(lo, hi, n_grid):
            p = replace(baseline_params(base), **{lam: float(v)})
            r = risk(p)
            grp = sum(getattr(r, t) for t in terms)
            # grp already carries the factor lambda_j, so dR/dlambda_j = grp/v
            # and the elasticity is simply grp/R -- the group's share of R.
            r_unit = sum(getattr(risk(replace(baseline_params(base), **{lam: 1.0})), t)
                         for t in terms)
            rows.append({
                "weight": LAMBDA_NAME[lam], "symbol": lam, "value": float(v),
                "terms_weighted": " + ".join(terms),
                "R": r.R, "group_value": grp, "group_share_of_R": grp / r.R,
                "elasticity": grp / r.R, "dR_dlambda": r_unit,
                "R_change_vs_paper": r.R - R_PAPER(cfg),
            })
    df = pd.DataFrame(rows)
    # Baseline row per weight, for the headline numbers.
    df["is_paper_value"] = np.isclose(df["value"], 1.0, atol=1e-9)
    return df


def lambda_elasticity_summary(cfg: dict) -> pd.DataFrame:
    """One row per weight at the paper's unit values: the exact elasticity, and
    a numerical check that it equals the analytic group share."""
    p = baseline_params(cfg["baseline"])
    r = risk(p)
    rows = []
    for lam, terms in LAMBDA_GROUP.items():
        grp = sum(getattr(r, t) for t in terms)
        h = 1e-6
        num = (risk(replace(p, **{lam: getattr(p, lam) + h})).R - r.R) / h
        rows.append({
            "weight": LAMBDA_NAME[lam], "symbol": lam,
            "terms_weighted": " + ".join(terms),
            "group_value": grp, "elasticity_of_R": grp / r.R,
            "numeric_dR_dlambda": num, "analytic_dR_dlambda": grp,
            "identity_holds": abs(num - grp) < 1e-6,
        })
    rows.append({
        "weight": "(unweighted)", "symbol": "-", "terms_weighted": "atomicity_CC",
        "group_value": r.atomicity_CC, "elasticity_of_R": r.atomicity_CC / r.R,
        "numeric_dR_dlambda": np.nan, "analytic_dR_dlambda": np.nan,
        "identity_holds": True,
    })
    return pd.DataFrame(rows).sort_values("elasticity_of_R", ascending=False).reset_index(drop=True)


def lambda_group_scenarios(cfg: dict, scenarios: dict) -> pd.DataFrame:
    """Each weight's elasticity across the paper's scenarios: does the ordering
    of the risk families survive changes of regime?"""
    rows = []
    for name, over in scenarios.items():
        p = baseline_params({**cfg["baseline"], **over})
        r = risk(p)
        row = {"scenario": name, "R": r.R}
        for lam, terms in LAMBDA_GROUP.items():
            row[LAMBDA_NAME[lam]] = sum(getattr(r, t) for t in terms) / r.R
        row["(unweighted) 2 p_e"] = r.atomicity_CC / r.R
        row["dominant_family"] = max(
            [(LAMBDA_NAME[l], sum(getattr(r, t) for t in ts) / r.R) for l, ts in LAMBDA_GROUP.items()]
            + [("(unweighted) 2 p_e", r.atomicity_CC / r.R)], key=lambda kv: kv[1])[0]
        rows.append(row)
    return pd.DataFrame(rows)


def fit_lambdas(cfg: dict) -> pd.DataFrame:
    """Reference only -- NOT a study deliverable.

    Fits the weights against simulated outcomes by non-negative least squares.
    Retained because it documents why the study does not report fitted weights:
    the simulator's price process is zero-mean, so an expected-value target
    drives lambda_1 towards zero for reasons that are a property of the
    simulator, not of the metric.  The weights are treated as sensitivity dials
    (see ``lambda_sensitivity``), not as quantities to estimate.
    """
    lf = cfg["lambda_fit"]
    rng = np.random.default_rng(cfg["study"]["seed"] + 3)
    pr = _problem(cfg)
    lo = np.array([b[0] for b in pr["bounds"]])
    hi = np.array([b[1] for b in pr["bounds"]])
    X = lo + rng.random((lf["n_points"], len(BOX_KEYS))) * (hi - lo)

    A, ys = [], {b: [] for b in BRIDGES}
    for i, x in enumerate(X):
        p = params_from_box(x, cfg["baseline"])
        p = replace(p, l1=1.0, l2=1.0, l3=1.0)          # unit weights: read regressors off
        r = risk(p)
        A.append([r.price_C + r.price_CC, r.slippage_C, r.competition_C + r.competition_CC])
        m = simulate_metrics(p, cfg, seed=cfg["study"]["seed"] + 3000 + i)
        for b in BRIDGES:
            ys[b].append(m[b] - r.atomicity_CC)         # 2*p_e is unweighted
    A = np.asarray(A)

    names = ["lambda_1 (drift)", "lambda_2 (slippage)", "lambda_3 (competition)"]
    out = []
    for b in BRIDGES:
        y = np.asarray(ys[b])
        coef, _ = nnls(A, y)
        boot = np.empty((lf["n_boot"], 3))
        for j in range(lf["n_boot"]):
            idx = rng.integers(0, len(y), len(y))
            boot[j], _ = nnls(A[idx], y[idx])
        loq, hiq = np.percentile(boot, 2.5, axis=0), np.percentile(boot, 97.5, axis=0)
        out.append(pd.DataFrame({
            "bridge": b, "weight": names, "paper_value": 1.0, "fitted": coef,
            "ci_low": loq, "ci_high": hiq,
            "excludes_one": [not (l <= 1.0 <= h) for l, h in zip(loq, hiq)],
        }))
    return pd.concat(out, ignore_index=True)


# --- 5. convergence and seed stability --------------------------------------

def convergence(cfg: dict) -> pd.DataFrame:
    p = baseline_params(cfg["baseline"])
    rows = []
    for n in cfg["convergence"]["trial_counts"]:
        ds = [simulate_decay(p, cfg, n_trials=n, seed=cfg["study"]["seed"] + s)
              for s in range(cfg["convergence"]["n_seeds"])]
        rows.append({"n_trials": n, "mean_decay": np.mean(ds), "sd_across_seeds": np.std(ds),
                     "half_width_95": 1.96 * np.std(ds) / np.sqrt(len(ds))})
    return pd.DataFrame(rows)


def scenario_table(cfg: dict, scenarios: dict) -> pd.DataFrame:
    """R and simulated decay for each named scenario in the repo config."""
    rows = []
    for name, over in scenarios.items():
        merged = {**cfg["baseline"], **over}
        p = baseline_params(merged)
        tv = term_values(p)
        m = simulate_metrics(p, cfg, seed=cfg["study"]["seed"])
        rows.append({"scenario": name, **{t: tv[t] for t in TERMS}, "R": tv["R"],
                     **{f"sim_{b}": m[b] for b in BRIDGES},
                     "p_loss": m["p_loss"], "gap_expected": tv["R"] - m["expected"],
                     "gap_risk_adj": tv["R"] - m["risk_adj"]})
    return pd.DataFrame(rows).sort_values("R", ascending=False).reset_index(drop=True)
