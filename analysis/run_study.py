#!/usr/bin/env python
"""Run the full sensitivity study and write every table to results/.

    python analysis/run_study.py [--config analysis/sensitivity.yaml]
                                 [--out analysis/results] [--quick]

Reproducibility: all randomness derives from ``study.seed`` in the config, so
two runs of the same config produce byte-identical CSVs.  ``--quick`` shrinks
the sample sizes for a smoke test; it does NOT produce publishable numbers and
stamps ``quick: true`` into the manifest.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

import yaml

from harness import load_config, main_equivalence_table, write_tables
import studies as S


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(Path(__file__).parent / "sensitivity.yaml"))
    ap.add_argument("--out", default=str(Path(__file__).parent / "results"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.quick:
        cfg["study"]["n_trials"] = 4000
        cfg["sobol"]["n_base"] = 256
        cfg["lambda_fit"] = {**cfg["lambda_fit"], "n_points": 32, "n_boot": 50}
        cfg["convergence"] = {"trial_counts": [2000, 5000], "n_seeds": 3}
        cfg["study"]["quick"] = True

    n_ref = 40 if args.quick else 120
    repo_cfg = yaml.safe_load((Path(__file__).parent.parent / "xchain_risk" / "config.yaml").read_text())
    scenarios = repo_cfg.get("scenarios", {})

    steps = [
        ("main_equivalence", lambda: main_equivalence_table(cfg)),
        ("term_decomposition", lambda: S.decomposition(cfg)),
        ("term_variance", lambda: S.term_variance(cfg, n=512 if args.quick else 4096)),
        ("sobol_nominal", lambda: S.sobol_indices(cfg, 1.0, "nominal")),
        ("sobol_narrow", lambda: S.sobol_indices(cfg, cfg["box_variants"]["narrow"], "narrow")),
        ("sobol_wide", lambda: S.sobol_indices(cfg, cfg["box_variants"]["wide"], "wide")),
        ("local_elasticity", lambda: S.local_elasticity(cfg)),
        ("term_ablation", lambda: S.ablation(cfg, n_points=n_ref)),
        ("refinement_payoff", lambda: S.refinement_payoff(cfg, n_points=n_ref)),
        ("lambda_sensitivity", lambda: S.lambda_sensitivity(cfg)),
        ("lambda_elasticity", lambda: S.lambda_elasticity_summary(cfg)),
        ("lambda_group_scenarios", lambda: S.lambda_group_scenarios(cfg, scenarios)),
        ("convergence", lambda: S.convergence(cfg)),
        ("scenarios", lambda: S.scenario_table(cfg, scenarios)),
    ]

    tables, t0 = {}, time.time()
    for name, fn in steps:
        t = time.time()
        tables[name] = fn()
        print(f"  {name:22s} {len(tables[name]):>4} rows  {time.time()-t:6.1f}s", flush=True)

    out = write_tables(args.out, tables, cfg)
    print(f"wrote {len(tables)} tables to {out} in {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
