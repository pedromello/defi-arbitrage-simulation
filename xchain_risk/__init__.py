"""xchain_risk -- the Section VI cross-chain arbitrage risk metric, runnable.

    from xchain_risk import RiskParams, risk, simulate_execution, sweep
    from xchain_risk.scenarios import PRESETS

    b = risk(PRESETS["cross-chain baseline"])
    b.R, b.R_C, b.R_CC          # total, single-chain, cross-chain overhead
    b.as_dict()                 # all six terms of eqs. (2)-(3)
"""

from .model import (
    RiskParams,
    RiskBreakdown,
    risk,
    net_revenue,
    revenue_scale,
    breakeven_revenue,
    better_ordering,
    cpmm_slippage,
    cpmm_output,
    competition_survival,
)
from .sim import ExecutionOutcome, simulate_execution, sweep, scenario_frame

__all__ = [
    "RiskParams", "RiskBreakdown", "risk", "net_revenue", "revenue_scale", "breakeven_revenue",
    "better_ordering", "cpmm_slippage", "cpmm_output", "competition_survival",
    "ExecutionOutcome", "simulate_execution", "sweep", "scenario_frame",
]
