"""Unit-consistency checks for the notional-vs-revenue base of R's terms.

`cpmm_slippage(V/L)` and `sigma` are fractions of the traded *notional* V;
R is a fraction of gross *revenue* G.  The paper's equation carries no V/G
factor, i.e. it implicitly assumes V == G.  `RiskParams.notional_usd`
exposes that assumption:

    notional_usd = None  ->  paper convention exactly (scale = 1)
    notional_usd = V     ->  costs charged on the base they act on

Test 1 pins the paper convention so no published number can drift.
Test 2 checks the corrected convention against an independent closed-form
optimal-size calculation that never touches the simulator.

Run:  PYTHONPATH=. python xchain_risk/test_units.py
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq

from .model import risk
from .scenarios import single_chain
from .sim import simulate_execution

# Values published in RISK_METRIC.md for the single-chain baseline.
BASELINE_R = 0.15444
BASELINE_SIM_MEAN = 94.45
BASELINE_SIM_P05 = 93.33


def test_paper_convention_unchanged() -> None:
    """notional_usd=None must reproduce every previously published number."""
    p = single_chain()
    assert p.notional_usd is None, "single_chain must default to the paper convention"
    assert abs(risk(p).R - BASELINE_R) < 5e-6, risk(p).R

    o = simulate_execution(p, G_expected=100.0, gas_usd=0.36, n_trials=200_000, seed=77)
    assert abs(o.pnl.mean() - BASELINE_SIM_MEAN) < 0.01, o.pnl.mean()
    assert abs(np.percentile(o.pnl, 5) - BASELINE_SIM_P05) < 0.01


def test_sizing_matches_closed_form() -> None:
    """With notional_usd set, the simulator reproduces the optimal trade size.

    Net profit in USD is  m*V - K*(v/(1+v))*V - gas  with v = V/L.  Its
    maximiser is independent of the simulator, so agreement is a genuine
    cross-check of the units rather than a restatement.
    """
    L, m, K, gas = 500_000.0, 0.03, 3, 0.68

    def net_closed(V: float) -> float:
        v = V / L
        return m * V - K * (v / (1.0 + v)) * V - gas

    v_star = brentq(lambda v: m - K * (v * v + 2 * v) / (1 + v) ** 2, 1e-12, 10.0)
    V_star = v_star * L

    # rule of thumb quoted in the write-up
    assert abs(v_star - m / (2 * K)) / v_star < 0.02, v_star

    # simulator, with slippage charged on notional, agrees at the optimum
    p = single_chain(depth_ratio=v_star, sigma=0.0, tau=0.0, notional_usd=V_star)
    o = simulate_execution(p, G_expected=m * V_star, gas_usd=gas,
                           n_trials=40_000, seed=901)
    assert abs(o.pnl.mean() - net_closed(V_star)) < 0.05, (o.pnl.mean(), net_closed(V_star))


def main() -> int:
    test_paper_convention_unchanged()
    print("paper convention (notional_usd=None) reproduces published values:")
    print(f"    R = {BASELINE_R}   sim mean = {BASELINE_SIM_MEAN}   p05 = {BASELINE_SIM_P05}")
    test_sizing_matches_closed_form()
    print("corrected convention reproduces the closed-form optimal size to <0.05 USD")
    print("\nall unit-consistency checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
