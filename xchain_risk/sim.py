"""Monte Carlo execution simulator and parameter sweeps.

`model.risk` gives the *analytic* decay factor R.  This module gives the
mechanistic counterpart: it plays out individual arbitrage attempts with
explicit random draws, so that

    E[realised PnL] / G_expected      (simulated)
    1 - R                             (analytic, model.risk)

can be put side by side.  Where they diverge you are seeing the cost of the
linearisations in the paper's closed form -- which is the whole point of
running the simulation rather than trusting the formula.

One trial of `simulate_execution` proceeds as the paper's sequential
implementation (Fig. 11a):

    1. Leg 1 executes on chain 1 over T blocks.  Its pools drift by
       N(0, sigma_k * sqrt(T)) each, and each swap pays CPMM price impact
       f_k(V).
    2. A competitor may take the opportunity first.  The race is Poisson with
       rate tau; leg 1 is lost with probability 1 - exp(-tau * T).  A lost
       race costs the gas already spent, not the notional.
    3. Leg 2 is issued only if leg 1 succeeded, and is exposed for T2 blocks.
       It fails outright with probability p_e; the paper charges that case a
       loss of magnitude G_expected (the inventory is stranded on the wrong
       chain), so we do the same.
    4. Surviving trials realise G_expected scaled by the accumulated price
       drift and slippage, minus gas.

Note the asymmetry that the closed form cannot express: attempts are
truncated (a failed leg 1 costs gas only), so the realised distribution is
strongly left-skewed and its *mean* can sit well away from the median
outcome an arbitrageur actually experiences.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

import numpy as np
import pandas as pd

from .model import RiskParams, cpmm_slippage, revenue_scale, risk

__all__ = [
    "ExecutionOutcome",
    "simulate_execution",
    "sweep",
    "scenario_frame",
]


@dataclass
class ExecutionOutcome:
    """Per-trial results of a Monte Carlo execution run."""

    pnl: np.ndarray             # realised PnL in the same units as G_expected
    status: np.ndarray          # 'success' | 'frontrun' | 'leg2_failed'
    G_expected: float
    gas_usd: float
    params: RiskParams

    def summary(self) -> dict:
        n = len(self.pnl)
        succ = self.status == "success"
        return {
            "label": self.params.label,
            "n_trials": n,
            "G_expected": self.G_expected,
            "mean_pnl": float(self.pnl.mean()),
            "median_pnl": float(np.median(self.pnl)),
            "p05_pnl": float(np.percentile(self.pnl, 5)),
            "p95_pnl": float(np.percentile(self.pnl, 95)),
            "std_pnl": float(self.pnl.std(ddof=1)) if n > 1 else 0.0,
            "prob_profit": float((self.pnl > 0).mean()),
            "prob_frontrun": float((self.status == "frontrun").mean()),
            "prob_leg2_failed": float((self.status == "leg2_failed").mean()),
            "prob_success": float(succ.mean()),
            # simulated decay: 1 - E[pnl]/G  is the empirical analogue of R
            "R_simulated": float(1.0 - self.pnl.mean() / self.G_expected)
            if self.G_expected
            else np.nan,
            "R_analytic": risk(self.params).R,
        }


def simulate_execution(
    p: RiskParams,
    G_expected: float = 100.0,
    gas_usd: float = 0.36,
    n_trials: int = 20_000,
    seed: int | None = 0,
    charge_loss_on_leg2_failure: bool = True,
) -> ExecutionOutcome:
    """Play out `n_trials` sequential cross-chain arbitrage attempts.

    Parameters
    ----------
    G_expected : gross revenue the framework predicts, net of fees.
    gas_usd : transaction fee paid per attempt regardless of outcome.  The
        paper's measured average across PancakeSwap transactions is 0.36 USD.
    charge_loss_on_leg2_failure : follow the paper in charging a failed
        second leg a loss of magnitude G_expected (which is what makes the
        non-atomicity term 2 * p_e rather than p_e).  Set False to model an
        arbitrageur who can unwind the stranded position at no loss.
    """
    p.validate()
    rng = np.random.default_rng(seed)

    sig = p.sigma_vec()
    f = cpmm_slippage(p.depth_vec(), fee=p.fee)
    K1 = p.K1

    # --- price drift accumulated over each leg's exposure window ---
    drift1 = rng.normal(0.0, 1.0, (n_trials, K1)) * (sig[:K1] * np.sqrt(p.T))
    drift2 = rng.normal(0.0, 1.0, (n_trials, p.K - K1)) * (sig[K1:] * np.sqrt(p.T2))
    total_drift = drift1.sum(axis=1) + drift2.sum(axis=1)

    # --- deterministic price impact across all swaps ---
    slip = f.sum()

    # --- competition race on leg 1 (Poisson, rate tau over T blocks) ---
    lost_race = rng.random(n_trials) < (1.0 - np.exp(-p.tau * p.T))

    # --- non-atomic failure of leg 2, conditional on leg 1 landing ---
    leg2_fail = rng.random(n_trials) < p.p_e

    status = np.full(n_trials, "success", dtype=object)
    status[lost_race] = "frontrun"
    status[~lost_race & leg2_fail] = "leg2_failed"

    # `total_drift` and `slip` are fractions of the traded NOTIONAL, whereas
    # G_expected is revenue.  scale = V / G converts them; it is 1.0 in the
    # paper's implicit V == G convention (notional_usd=None).
    scale = revenue_scale(p, G_expected)
    pnl = G_expected * (1.0 + scale * (total_drift - slip)) - gas_usd
    pnl[lost_race] = -gas_usd
    if charge_loss_on_leg2_failure:
        pnl[~lost_race & leg2_fail] = -G_expected - gas_usd
    else:
        pnl[~lost_race & leg2_fail] = -gas_usd

    return ExecutionOutcome(
        pnl=pnl, status=status, G_expected=G_expected, gas_usd=gas_usd, params=p
    )


def sweep(
    base: RiskParams,
    grid: dict[str, Iterable],
    G_expected: float = 100.0,
    gas_usd: float = 0.36,
    n_trials: int = 5_000,
    seed: int = 0,
    simulate: bool = True,
    label_fn: Callable[[dict], str] | None = None,
) -> pd.DataFrame:
    """Cartesian sweep over RiskParams fields, returning one tidy row per cell.

    Every row carries the six analytic terms of eqs. (2)-(3), R_C, R_CC, R,
    and -- when `simulate` -- the Monte Carlo summary for the same cell, so
    formula and simulation are always compared on identical parameters.

    >>> sweep(RiskParams(), {"p_e": [0.0, 0.1], "T2": [12.0, 30.0]})
    """
    import itertools

    keys = list(grid)
    rows = []
    for i, combo in enumerate(itertools.product(*(list(grid[k]) for k in keys))):
        kw = dict(zip(keys, combo))
        p = base.replace(**kw)
        if label_fn is not None:
            p.label = label_fn(kw)
        row = {**kw}
        row.update(risk(p).as_dict())
        row["K"] = p.K
        row["net_expected"] = (1.0 - row["R"]) * G_expected
        if simulate:
            out = simulate_execution(
                p, G_expected=G_expected, gas_usd=gas_usd,
                n_trials=n_trials, seed=seed + i,
            )
            s = out.summary()
            row.update({k: v for k, v in s.items() if k not in row and k != "label"})
        rows.append(row)
    return pd.DataFrame(rows)


def scenario_frame(
    scenarios: dict[str, RiskParams],
    G_expected: float | dict[str, float] = 100.0,
    **kw,
) -> pd.DataFrame:
    """Evaluate a set of named scenarios into one tidy frame."""
    rows = []
    for name, p in scenarios.items():
        p = p.replace(label=name)
        G = G_expected[name] if isinstance(G_expected, dict) else G_expected
        row = {"scenario": name}
        row.update(risk(p).as_dict())
        row["K"] = p.K
        row["G_expected"] = G
        row["net_expected"] = (1.0 - row["R"]) * G
        out = simulate_execution(p, G_expected=G, **kw)
        s = out.summary()
        row.update({k: v for k, v in s.items() if k not in row and k != "label"})
        rows.append(row)
    return pd.DataFrame(rows)
