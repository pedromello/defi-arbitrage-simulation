"""Pipeline entry point.

    python -m xchain_risk.run --config xchain_risk/config.yaml --out results/

Reads one YAML config, evaluates every scenario, sweep, and grid cell it
declares, and writes tidy CSVs plus a run manifest.  Nothing is hardcoded in
this file: to change the study, edit the config and re-run.

Outputs
-------
scenarios.csv   one row per named scenario: the six terms of eqs. (2)-(3),
                R_C, R_CC, R, the Monte Carlo summary, and breakeven revenue
sweeps.csv      one-at-a-time sensitivity, long format (field, value, ...)
grid.csv        two-way grid over the config's x/y fields
ordering.csv    per-scenario leg-ordering comparison (paper observation (ii))
viability.csv   per revenue band x scenario: is the opportunity still worth
                taking once R and gas are charged?
ablation.csv    one risk source switched off at a time; the formula's drop in R
                next to the simulation's, exposing which terms over-charge
manifest.json   config echo, versions, seeds -- enough to reproduce the run
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .model import RiskParams, risk, better_ordering, breakeven_revenue
from .sim import simulate_execution


def load_config(path: str | Path) -> dict:
    with open(path) as fh:
        return yaml.safe_load(fh)


def build_params(base: dict, delta: dict | None = None, label: str = "") -> RiskParams:
    kw = dict(base)
    kw.update(delta or {})
    kw["label"] = label
    return RiskParams(**kw)


def run_scenarios(cfg: dict) -> pd.DataFrame:
    r = cfg["run"]
    rows = []
    for i, (name, delta) in enumerate(cfg["scenarios"].items()):
        p = build_params(cfg["base"], delta, label=name)
        out = simulate_execution(
            p, G_expected=r["G_expected"], gas_usd=r["gas_usd"],
            n_trials=r["n_trials"], seed=r["seed"] + i,
        )
        row = {"scenario": name, "K": p.K, "K1": p.K1, "K2": p.K2,
               "T": p.T, "T2": p.T2, "tau": p.tau, "p_e": p.p_e}
        row.update(risk(p).as_dict())
        row.update({k: v for k, v in out.summary().items() if k != "label"})
        row["net_expected"] = (1.0 - row["R"]) * r["G_expected"]
        row["breakeven_G_usd"] = breakeven_revenue(r["gas_usd"], p)
        rows.append(row)
    return pd.DataFrame(rows)


def run_sweeps(cfg: dict) -> pd.DataFrame:
    r = cfg["run"]
    rows = []
    for j, (field, values) in enumerate(cfg["sweeps"].items()):
        for i, v in enumerate(values):
            p = build_params(cfg["base"], {field: v}, label=f"{field}={v}")
            out = simulate_execution(
                p, G_expected=r["G_expected"], gas_usd=r["gas_usd"],
                n_trials=r["n_trials"], seed=r["seed"] + 1000 * j + i,
            )
            row = {"field": field, "value": v}
            row.update(risk(p).as_dict())
            row.update({k: val for k, val in out.summary().items() if k != "label"})
            row["breakeven_G_usd"] = breakeven_revenue(r["gas_usd"], p)
            rows.append(row)
    return pd.DataFrame(rows)


def run_grid(cfg: dict) -> pd.DataFrame:
    r, g = cfg["run"], cfg["grid"]
    xf, yf = g["x"]["field"], g["y"]["field"]
    rows = []
    for i, xv in enumerate(g["x"]["values"]):
        for j, yv in enumerate(g["y"]["values"]):
            p = build_params(cfg["base"], {xf: xv, yf: yv})
            row = {xf: xv, yf: yv}
            row.update(risk(p).as_dict())
            row["breakeven_G_usd"] = breakeven_revenue(r["gas_usd"], p)
            rows.append(row)
    return pd.DataFrame(rows)


def run_ordering(cfg: dict) -> pd.DataFrame:
    rows = []
    for name, delta in cfg["scenarios"].items():
        p = build_params(cfg["base"], delta, label=name)
        if p.K2 == 0:          # single-chain: no ordering choice exists
            continue
        rows.append({"scenario": name, **better_ordering(p)})
    return pd.DataFrame(rows)


def run_viability(cfg: dict, scen: pd.DataFrame) -> pd.DataFrame:
    """For each revenue band, does a representative opportunity survive R?"""
    gas = cfg["run"]["gas_usd"]
    rows = []
    for _, s in scen.iterrows():
        for band, (lo, hi) in cfg["revenue_bands"].items():
            G = float(np.sqrt(lo * hi))    # geometric midpoint of the band
            net_naive = G - gas
            net_risked = (1.0 - s["R"]) * G - gas
            rows.append({
                "scenario": s["scenario"], "band": band,
                "band_lo": lo, "band_hi": hi, "G_representative": G,
                "R": s["R"],
                "net_naive_usd": net_naive,
                "net_risk_adjusted_usd": net_risked,
                "viable_naive": net_naive > 0,
                "viable_risk_adjusted": net_risked > 0,
                "breakeven_G_usd": s["breakeven_G_usd"],
                "band_fraction_viable": float(
                    np.clip((hi - max(lo, s["breakeven_G_usd"])) / (hi - lo), 0, 1)
                ),
            })
    return pd.DataFrame(rows)


def run_ablation(cfg: dict) -> pd.DataFrame:
    """Zero one risk source at a time; compare the formula's delta to the sim's.

    This is the diagnostic that shows *which* terms of R are honest.  For each
    term, `dR_analytic` is how much R drops when the term is switched off, and
    `dR_simulated` is how much the Monte Carlo's mean loss drops.  A term whose
    analytic delta exceeds its simulated delta is charging risk that the
    simulated arbitrageur does not actually pay on average.
    """
    r = cfg["run"]
    n = max(r["n_trials"], 200_000)     # the deltas are small; need the trials
    ablations = {
        "full model": {},
        "no price drift (sigma = 0)": {"sigma": 0.0},
        "no slippage (V = 0)": {"depth_ratio": 0.0},
        "no competition (tau = 0)": {"tau": 0.0},
        "no leg-2 failure (p_e = 0)": {"p_e": 0.0},
    }
    rows = []
    for i, (name, delta) in enumerate(ablations.items()):
        p = build_params(cfg["base"], delta, label=name)
        out = simulate_execution(
            p, G_expected=r["G_expected"], gas_usd=r["gas_usd"],
            n_trials=n, seed=r["seed"] + 5000 + i,
        )
        s = out.summary()
        rows.append({
            "ablation": name,
            "R_analytic": risk(p).R,
            "R_simulated": s["R_simulated"],
            "mean_pnl": s["mean_pnl"],
            "median_pnl": s["median_pnl"],
            "std_pnl": s["std_pnl"],
            "p05_pnl": s["p05_pnl"],
            "prob_profit": s["prob_profit"],
            "n_trials": n,
        })
    df = pd.DataFrame(rows)
    full = df.iloc[0]
    df["dR_analytic"] = full["R_analytic"] - df["R_analytic"]
    df["dR_simulated"] = full["R_simulated"] - df["R_simulated"]

    # Monte Carlo standard error of R_simulated = 1 - mean(PnL)/G is
    # sd(PnL) / (sqrt(n) * G); the delta against the full model combines two
    # independent runs, hence the quadrature sum.
    G = r["G_expected"]
    df["se_R_simulated"] = df["std_pnl"] / (np.sqrt(df["n_trials"]) * G)
    df["se_dR_simulated"] = np.sqrt(
        df["se_R_simulated"] ** 2 + float(full["std_pnl"]) ** 2 / (n * G**2)
    )
    df.loc[0, "se_dR_simulated"] = 0.0

    # A term is "resolved" only if the simulation's response is bigger than its
    # own noise floor; otherwise the ratio below would divide by noise.
    df["resolved"] = df["dR_simulated"].abs() > 2 * df["se_dR_simulated"]

    # >1 means the formula charges more than the simulated arbitrageur loses.
    # Left as NaN where the simulated response is indistinguishable from zero
    # -- there the finding is "charges risk with no mean cost at all", which a
    # ratio cannot express.
    df["overcharge_ratio"] = np.where(
        df["resolved"], df["dR_analytic"] / df["dR_simulated"].replace(0, np.nan), np.nan
    )
    df.loc[0, ["overcharge_ratio", "resolved"]] = [np.nan, True]
    return df


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default=None, help="overrides run.out_dir")
    ap.add_argument("--n-trials", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    if args.n_trials is not None:
        cfg["run"]["n_trials"] = args.n_trials
    if args.seed is not None:
        cfg["run"]["seed"] = args.seed
    out = Path(args.out or cfg["run"]["out_dir"])
    out.mkdir(parents=True, exist_ok=True)

    scen = run_scenarios(cfg)
    tables = {
        "scenarios": scen,
        "sweeps": run_sweeps(cfg),
        "grid": run_grid(cfg),
        "ordering": run_ordering(cfg),
        "viability": run_viability(cfg, scen),
        "ablation": run_ablation(cfg),
    }
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)

    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "config_path": str(args.config),
        "config": cfg,
        "rows": {k: len(v) for k, v in tables.items()},
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))

    for name, df in tables.items():
        print(f"{name}.csv: {len(df)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
