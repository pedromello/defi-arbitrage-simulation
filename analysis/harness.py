"""Reproducible sensitivity study of the published risk metric R.

Everything the study does is driven by ``sensitivity.yaml``.  No study-specific
constant appears in this file: changing the study means editing the config.

The metric under test is the paper's R exactly as published (TNSM Section VI).
Nothing here modifies ``xchain_risk.model``; refinement variants are computed as
*separate* quantities and reported alongside, never substituted silently.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from xchain_risk.model import RiskParams, risk
from xchain_risk.sim import simulate_execution

# The six additive terms of the published R, in the order Section VI presents
# them: R_C = drift + slippage + competition, then R_CC = drift + competition +
# non-atomicity.
TERMS = [
    "price_C",
    "slippage_C",
    "competition_C",
    "price_CC",
    "competition_CC",
    "atomicity_CC",
]
TERM_LABEL = {
    "price_C": r"$\lambda_1 T \sum \sigma_k$",
    "slippage_C": r"$\lambda_2 \sum f_k(V)$",
    "competition_C": r"$\lambda_3 T \tau$",
    "price_CC": r"$\lambda_1 (T_2-T) \sum \sigma_k$",
    "competition_CC": r"$\lambda_3 T_2 \tau$",
    "atomicity_CC": r"$2 p_e$",
}
# The ten inputs of the global analysis: seven physical, three calibration.
BOX_KEYS = ["T", "T2_over_T", "sigma1", "sigma2", "depth_ratio", "tau", "p_e",
            "l1", "l2", "l3"]


def load_config(path: str | Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text())
    for key in ("study", "baseline", "box", "sobol"):
        if key not in cfg:
            raise KeyError(f"config is missing required section '{key}'")
    return cfg


def params_from_box(vec, baseline: dict) -> RiskParams:
    """Build RiskParams from a point in the 10-D box.

    ``sigma1``/``sigma2`` are the per-pool volatilities on the first and second
    chain; the model takes one value per swap, so each is repeated K1 (resp. K2)
    times.  ``T2_over_T`` is sampled instead of T2 directly so that the
    constraint T2 >= T from Section VI holds by construction.
    """
    d = dict(zip(BOX_KEYS, vec))
    K1, K2 = int(baseline["K1"]), int(baseline["K2"])
    return RiskParams(
        K1=K1,
        K2=K2,
        T=float(d["T"]),
        T2=float(d["T"]) * float(d["T2_over_T"]),
        sigma=[d["sigma1"]] * K1 + [d["sigma2"]] * K2,
        depth_ratio=float(d["depth_ratio"]),
        tau=float(d["tau"]),
        p_e=float(d["p_e"]),
        l1=float(d["l1"]),
        l2=float(d["l2"]),
        l3=float(d["l3"]),
        vol_time_exp=float(baseline.get("vol_time_exp", 1.0)),
    )


def baseline_params(baseline: dict) -> RiskParams:
    fields = RiskParams.__dataclass_fields__
    return RiskParams(**{k: v for k, v in baseline.items() if k in fields})


def term_values(p: RiskParams) -> dict:
    r = risk(p)
    out = {t: getattr(r, t) for t in TERMS}
    out["R"] = r.R
    out["R_C"] = r.R_C
    out["R_CC"] = r.R_CC
    return out


# --- the bridge between the two scales -------------------------------------
# The simulator returns per-trial PnL in USD; R is a dimensionless decay factor
# defined by  net expected revenue = (1 - R) * G_expected.  Inverting that
# definition is the only way the two are comparable.

def decay_from_pnl(pnl: np.ndarray, G: float) -> float:
    """R implied by simulated outcomes: 1 - E[PnL]/G_expected.

    NOTE this is an EXPECTED-VALUE yardstick.  The simulator draws price drift
    from a zero-mean normal (sim.py: ``rng.normal(0.0, 1.0, ...)``), so E[drift]
    = 0 and this metric is *structurally blind* to the volatility terms: setting
    sigma to zero leaves the mean PnL unchanged up to sampling noise.  Judging
    the drift terms against this metric alone is a category error -- use
    ``decay_metrics`` and report every bridge.
    """
    return 1.0 - float(np.mean(pnl)) / G


def decay_metrics(pnl: np.ndarray, G: float, k: float = 1.0, q: float = 0.05,
                  status: np.ndarray | None = None) -> dict:
    """Every yardstick, computed from one set of draws.

    expected  : 1 - E[PnL]/G                  -- the paper's literal definition;
                blind to zero-mean volatility (see decay_from_pnl).
    risk_adj  : 1 - (E[PnL] - k*sd[PnL])/G    -- charges total dispersion at k
                standard deviations.
    cvar      : 1 - CVaR_q[PnL]/G             -- mean of the worst q tail; what a
                capital-constrained arbitrageur actually faces.
    exec_adj  : the same k-sigma charge computed on SUCCESSFUL executions only.

    Why exec_adj exists.  At the paper's baseline the unconditional dispersion is
    99.7% attributable to the discrete failure events (a failed second leg costs
    -G, dwarfing any price move), so ``risk_adj`` and ``cvar`` are jump-dominated
    and register the drift terms only weakly.  Conditioning on successful
    execution removes the jump mass and isolates exactly the continuous price
    risk that the sigma terms price.

    Its blind spot is the mirror image: conditioning on success DISCARDS the
    frontrun and failed-leg trials, so exec_adj cannot see the competition or
    non-atomicity terms at all -- those are visible only in the unconditional
    bridges.  No single bridge sees every term; that is why all four are
    reported and each term is read on a bridge that can see it.
    """
    pnl = np.asarray(pnl, dtype=float)
    mu, sd = float(pnl.mean()), float(pnl.std())
    tail = pnl[pnl <= np.quantile(pnl, q)]
    out = {
        "expected": 1.0 - mu / G,
        "risk_adj": 1.0 - (mu - k * sd) / G,
        "cvar": 1.0 - float(tail.mean()) / G if tail.size else np.nan,
        "p_loss": float((pnl < 0).mean()),
    }
    if status is not None:
        ok = np.asarray(status) == "success"
        if ok.sum() > 10:
            s = pnl[ok]
            out["exec_adj"] = 1.0 - (float(s.mean()) - k * float(s.std())) / G
        else:
            out["exec_adj"] = np.nan
    else:
        out["exec_adj"] = np.nan
    return out


# The bridges reported side by side everywhere in the study.  Ordered from the
# paper's literal definition to the most mechanism-specific.
BRIDGES = ["expected", "risk_adj", "cvar", "exec_adj"]


def simulate_decay(p: RiskParams, cfg: dict, n_trials=None, seed=0) -> float:
    st = cfg["study"]
    out = simulate_execution(
        p,
        G_expected=st["G_expected"],
        gas_usd=st["gas_usd"],
        n_trials=int(n_trials or st["n_trials"]),
        seed=seed,
    )
    return decay_from_pnl(out.pnl, st["G_expected"])


def simulate_metrics(p: RiskParams, cfg: dict, n_trials=None, seed=0) -> dict:
    """All bridges for one parameter point, from a single simulation."""
    st = cfg["study"]
    out = simulate_execution(
        p,
        G_expected=st["G_expected"],
        gas_usd=st["gas_usd"],
        n_trials=int(n_trials or st["n_trials"]),
        seed=seed,
    )
    return decay_metrics(out.pnl, st["G_expected"],
                         k=float(st.get("risk_adj_k", 1.0)),
                         q=float(st.get("cvar_q", 0.05)),
                         status=out.status)


def simulate_pnl(p: RiskParams, cfg: dict, n_trials=None, seed=0) -> np.ndarray:
    st = cfg["study"]
    return simulate_execution(
        p,
        G_expected=st["G_expected"],
        gas_usd=st["gas_usd"],
        n_trials=int(n_trials or st["n_trials"]),
        seed=seed,
    ).pnl


# --- equivalence with the original main-branch implementation ---------------

def main_branch_rcc(T: float, dT: float, sigma: float, tau: float, p_e: float,
                    l1: float = 1.0, l3: float = 1.0) -> float:
    """R_cc exactly as computed on the repository's ``main`` branch.

    Transcribed from ``cross_chain_arbitrage_sim.py`` lines 99-102 plus the
    ``2 * p_e`` added in ``cross_chain_risk_comb.py``:

        volatility_risk  = lambda_1 * delta_T * sigma_k_sum
        competition_risk = lambda_3 * T2 * tau
        R_cc             = volatility_risk + competition_risk + 2 * p_e
    """
    T2 = T + dT
    return l1 * dT * sigma + l3 * T2 * tau + 2.0 * p_e


def main_equivalence_table(cfg: dict) -> pd.DataFrame:
    """Assert the pipeline reproduces the main-branch formula to machine precision.

    Uses K1=K2=1 with zero volatility on the first-chain pool, so the pipeline's
    R_CC reduces to exactly the quantity main computes.
    """
    rows = []
    for pt in cfg["main_equivalence"]["points"]:
        T, dT = float(pt["T"]), float(pt["dT"])
        p = RiskParams(K1=1, K2=1, T=T, T2=T + dT,
                       sigma=[0.0, float(pt["sigma"])], depth_ratio=0.0,
                       tau=float(pt["tau"]), p_e=float(pt["p_e"]),
                       l1=1.0, l2=1.0, l3=1.0)
        got = risk(p).R_CC
        want = main_branch_rcc(T, dT, pt["sigma"], pt["tau"], pt["p_e"])
        rows.append({"T": T, "delta_T": dT, "sigma": pt["sigma"],
                     "tau": pt["tau"], "p_e": pt["p_e"],
                     "main_R_cc": want, "pipeline_R_CC": got,
                     "abs_difference": abs(got - want)})
    df = pd.DataFrame(rows)
    worst = df["abs_difference"].max()
    if worst > 1e-12:
        raise AssertionError(
            f"pipeline diverges from main-branch formula by {worst:.3e}")
    return df


# --- provenance -------------------------------------------------------------

def _git(*args) -> str:
    try:
        return subprocess.run(["git", *args], cwd=Path(__file__).parent.parent,
                              capture_output=True, text=True).stdout.strip()
    except Exception:
        return "unknown"


def manifest(cfg: dict, tables: dict, out_dir: Path) -> dict:
    sha = _git("rev-parse", "HEAD") or "unknown"
    # The pin exists to guarantee the *model* code has not drifted since the
    # commit the study was validated against.  Comparing HEAD's SHA would flip
    # to False on every later commit -- including ones that touch only
    # analysis/ -- so compare the tree hash of the model package instead.  This
    # is the claim we actually need: same model code, therefore same results.
    pin = cfg["study"]["pinned_commit"]
    model_dir = cfg["study"].get("model_dir", "xchain_risk")
    tree_now = _git("rev-parse", f"HEAD:{model_dir}")
    tree_pin = _git("rev-parse", f"{pin}:{model_dir}")
    model_unchanged = bool(tree_now) and tree_now == tree_pin
    cfg_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]
    import scipy
    from importlib.metadata import PackageNotFoundError, version as _pkgver
    try:
        salib_ver = _pkgver("SALib")
    except PackageNotFoundError:
        salib_ver = "unknown"
    return {
        "study": cfg["study"]["name"],
        "git_commit": sha,
        "pinned_commit": pin,
        "model_dir": model_dir,
        "model_tree_sha": tree_now,
        "model_unchanged_since_pin": model_unchanged,
        "config_sha256_16": cfg_hash,
        "master_seed": cfg["study"]["seed"],
        "n_trials": cfg["study"]["n_trials"],
        "tables": {k: {"rows": len(v), "cols": list(v.columns)} for k, v in tables.items()},
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "SALib": salib_ver,
        },
    }


def write_tables(out_dir: str | Path, tables: dict, cfg: dict) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
    (out / "manifest.json").write_text(json.dumps(manifest(cfg, tables, out), indent=2))
    return out
