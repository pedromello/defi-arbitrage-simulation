"""Cross-chain arbitrage risk model.

Implements the risk decay factor R of Section VI of

    O. Mazor and O. Rottenstreich, "Cross-chain Arbitrage in Decentralized
    Exchanges: An Empirical Study and Risk Analysis", IEEE TNSM (Jan 2026).

Risk enters as a *multiplicative decay on expected revenue*:

    net expected revenue = (1 - R) * G_expected

where G_expected already excludes gas/commission fees, and

    R = R_C + R_CC                                                        (1)

    R_C  = l1 * T * sum_{k=1..K} sigma_k
         + l2 * sum_{k=1..K} f_k(V)
         + l3 * T * tau                                                   (2)

    R_CC = l1 * (T2 - T) * sum_{k=K1+1..K1+K2} sigma_k
         + l3 * T2 * tau
         + 2 * p_e                                                        (3)

R_C is the risk an arbitrage would carry on a single chain (paper's aspects
(i) price change, (ii) slippage, (iii) liquidity, (iv) competition).  R_CC is
the overhead specific to cross-chain execution: the second leg is exposed for
T2 >= T rather than T, and non-atomicity contributes 2 * p_e -- the forgone
gain plus an assumed loss of equal absolute magnitude when leg 2 fails.

Symbols follow Table III of the paper:

    R, R_C, R_CC   risk (total, single-chain component, cross-chain overhead)
    K, K1, K2      number of swaps (total, on chain 1, on chain 2); K = K1 + K2
    T, T2          implementation time of the first, second transaction
    sigma_k        volatility value of pool k
    tau            competition risk per time unit
    l1, l2, l3     weights for the risk factors (paper's lambda_1..3)
    p_e            probability of unsuccessful implementation of a transaction

TWO PLACES WHERE THIS MODULE GOES BEYOND THE PAPER, both switchable:

1. f_k(V) is left unspecified in the paper ("the implied risk sum_k f_k(V)
   where V is an estimate of the volume traded").  `cpmm_slippage` derives it
   in closed form from the constant-product bonding curve of Section II --
   see that function's docstring.

2. The paper writes the price-change term linear in T.  Under a diffusion
   reading of "volatility" the exposure would grow as sqrt(T).  `vol_time_exp`
   selects between them; it defaults to 1.0 (the paper's form).
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Sequence

import numpy as np

__all__ = [
    "RiskParams",
    "RiskBreakdown",
    "cpmm_slippage",
    "cpmm_output",
    "competition_survival",
    "risk",
    "net_revenue",
    "revenue_scale",
    "breakeven_revenue",
    "better_ordering",
]


# --------------------------------------------------------------------------
# CPMM mechanics (Section II of the paper)
# --------------------------------------------------------------------------

def cpmm_output(alpha: float, beta: float, d_alpha: float, fee: float = 0.0) -> float:
    """Output amount of a constant-product swap.

    For a pool holding `alpha` of token A and `beta` of token B with
    alpha * beta = k, trading `d_alpha` of A for B under commission fee
    `fee` (paper's lambda, with gamma = 1 - fee) must satisfy

        (alpha + d_alpha * gamma) * (beta - d_beta) = k

    giving d_beta = beta * gamma * d_alpha / (alpha + gamma * d_alpha).
    """
    gamma = 1.0 - fee
    return beta * gamma * d_alpha / (alpha + gamma * d_alpha)


def cpmm_slippage(depth_ratio: np.ndarray | float, fee: float = 0.0) -> np.ndarray:
    """f_k(V): fractional revenue loss from price impact in pool k.

    DERIVED, not quoted from the paper.  Define the shortfall of a swap
    against the frictionless marginal rate beta/alpha:

        f_k = 1 - d_beta_actual / (d_alpha * beta / alpha)

    Substituting `cpmm_output` and writing v = d_alpha / alpha (the trade size
    as a fraction of the pool's reserve of the input token, i.e. the inverse
    of pool depth):

        f_k(V) = 1 - gamma / (1 + gamma * v)

    With fee = 0 (the paper excludes commission from G_expected, so slippage
    is counted net of it) this collapses to the familiar CPMM price impact

        f_k(V) = v / (1 + v).

    It is 0 for an infinitely deep pool, ~v for small trades, and -> 1 as the
    trade approaches the size of the reserve, which is exactly the paper's
    aspect (iii): a shallow pool caps the executable size and the marginal
    unit is priced ever worse.

    Parameters
    ----------
    depth_ratio : trade size V divided by the pool's reserve of the input
        token.  0.01 means the swap moves 1% of the reserve.
    fee : per-swap commission (0.0025 PancakeSwap, 0.003 QuickSwap).  Leave
        at 0 when fees are already netted out of G_expected.
    """
    v = np.asarray(depth_ratio, dtype=float)
    gamma = 1.0 - fee
    return 1.0 - gamma / (1.0 + gamma * v)


def competition_survival(tau: float, T: float) -> float:
    """Probability of NOT being front-run within time T, as exp(-tau * T).

    The paper's competition term l3 * T * tau is the first-order expansion of
    the loss probability 1 - exp(-tau * T) of a Poisson race with competitor
    arrival rate tau.  This function exposes the exact form so that the linear
    term can be checked against it (they agree to within 5% for tau*T < 0.1).
    """
    return float(np.exp(-tau * T))


# --------------------------------------------------------------------------
# Parameters
# --------------------------------------------------------------------------

@dataclass
class RiskParams:
    """One arbitrage configuration.

    Times T, T2 are in *blocks* by default (the paper measures arbitrage
    duration in consecutive blocks); sigma and tau must use the same unit.
    """

    # --- structure ---
    K1: int = 2                       # swaps on the first chain
    K2: int = 2                       # swaps on the second chain

    # --- timing ---
    T: float = 11.34                  # blocks; paper's mean arbitrage duration
    T2: float = 22.68                 # exposure of the second leg, T2 >= T

    # --- per-pool volatility, per unit time (len K1+K2, or scalar) ---
    sigma: Sequence[float] | float = 0.004

    # --- slippage: trade size as a fraction of each pool's reserve ---
    depth_ratio: Sequence[float] | float = 0.01
    fee: float = 0.0

    # --- trade size in the same currency as G_expected -------------------
    # `f_k(V)` and `sigma` are fractions of the *notional* V, but R is
    # expressed as a fraction of *revenue* G.  The two coincide only when
    # V == G, which is the paper's implicit convention (its Eq. for R has no
    # V/G factor).  Leave this None to reproduce that convention exactly;
    # set it to the real trade size to charge slippage and drift on the base
    # they physically act on.  See `revenue_scale`.
    notional_usd: float | None = None

    # --- competition arrival rate per unit time ---
    tau: float = 0.01

    # --- failure probability of the second (non-atomic) leg ---
    p_e: float = 0.05

    # --- weights (paper's lambda_1..3) ---
    l1: float = 1.0
    l2: float = 1.0
    l3: float = 1.0

    # --- model switch: 1.0 = paper's linear-in-T form, 0.5 = diffusion ---
    vol_time_exp: float = 1.0

    label: str = ""
    meta: dict = field(default_factory=dict)

    @property
    def K(self) -> int:
        return self.K1 + self.K2

    def sigma_vec(self) -> np.ndarray:
        return np.broadcast_to(np.asarray(self.sigma, dtype=float), (self.K,)).copy()

    def depth_vec(self) -> np.ndarray:
        return np.broadcast_to(np.asarray(self.depth_ratio, dtype=float), (self.K,)).copy()

    def validate(self) -> None:
        if self.K1 < 1 or self.K2 < 0:
            raise ValueError(f"need K1>=1, K2>=0; got K1={self.K1}, K2={self.K2}")
        if self.T2 < self.T:
            raise ValueError(f"T2 must be >= T (paper Sec. VI); got T2={self.T2} < T={self.T}")
        if not 0.0 <= self.p_e <= 1.0:
            raise ValueError(f"p_e must be a probability; got {self.p_e}")
        if np.any(self.sigma_vec() < 0) or np.any(self.depth_vec() < 0):
            raise ValueError("sigma and depth_ratio must be non-negative")

    def replace(self, **kw) -> "RiskParams":
        d = asdict(self)
        d.update(kw)
        return RiskParams(**d)


@dataclass
class RiskBreakdown:
    """R decomposed into the terms of eqs. (2) and (3)."""

    price_C: float        # l1 * T * sum_{1..K} sigma_k
    slippage_C: float     # l2 * sum_{1..K} f_k(V)
    competition_C: float  # l3 * T * tau
    price_CC: float       # l1 * (T2 - T) * sum_{K1+1..K} sigma_k
    competition_CC: float # l3 * T2 * tau
    atomicity_CC: float   # 2 * p_e

    @property
    def R_C(self) -> float:
        return self.price_C + self.slippage_C + self.competition_C

    @property
    def R_CC(self) -> float:
        return self.price_CC + self.competition_CC + self.atomicity_CC

    @property
    def R(self) -> float:
        return self.R_C + self.R_CC

    def as_dict(self) -> dict:
        d = asdict(self)
        d.update(R_C=self.R_C, R_CC=self.R_CC, R=self.R)
        return d


# --------------------------------------------------------------------------
# The risk metric
# --------------------------------------------------------------------------

def risk(p: RiskParams) -> RiskBreakdown:
    """Evaluate R = R_C + R_CC for one configuration, term by term."""
    p.validate()
    sig = p.sigma_vec()
    f = cpmm_slippage(p.depth_vec(), fee=p.fee)

    Te = p.T ** p.vol_time_exp
    T2e = p.T2 ** p.vol_time_exp

    leg2 = slice(p.K1, p.K)

    return RiskBreakdown(
        price_C=p.l1 * Te * sig.sum(),
        slippage_C=p.l2 * f.sum(),
        competition_C=p.l3 * p.T * p.tau,
        price_CC=p.l1 * (T2e - Te) * sig[leg2].sum(),
        competition_CC=p.l3 * p.T2 * p.tau,
        atomicity_CC=2.0 * p.p_e,
    )


def revenue_scale(p: RiskParams, G_expected: float) -> float:
    """Factor converting a *fraction of notional* into a *fraction of revenue*.

    `cpmm_slippage` and `sigma` are both fractions of the traded notional V,
    while R is defined as a fraction of the gross revenue G.  A cost of x*V
    is a cost of x*(V/G) in R's units.  The paper writes R with no such
    factor, i.e. it implicitly sets V = G; `notional_usd=None` reproduces
    that.  Setting `notional_usd` charges the costs on the base they act on.

    Returns 1.0 in the paper's convention, else V / G_expected.
    """
    if p.notional_usd is None:
        return 1.0
    if G_expected <= 0:
        raise ValueError("G_expected must be > 0 to scale notional-based costs")
    return float(p.notional_usd) / float(G_expected)


def net_revenue(G_expected: float, p: RiskParams) -> float:
    """(1 - R) * G_expected.  Negative when R > 1 (paper: possible in extremes)."""
    return (1.0 - risk(p).R) * G_expected


def breakeven_revenue(fee_usd: float, p: RiskParams) -> float:
    """Smallest gross revenue G at which the attempt still clears `fee_usd`.

    Solves (1 - R) * G = fee_usd.  Returns +inf when R >= 1: no revenue makes
    a risk-adjusted profit, because the decay factor has eaten the whole gain.
    """
    R = risk(p).R
    if R >= 1.0:
        return float("inf")
    return fee_usd / (1.0 - R)


def better_ordering(p: RiskParams) -> dict:
    """Paper observation (ii): which leg should be executed first?

    Only the *second* leg's pools are charged the extra exposure (T2 - T), so
    swapping which chain goes first changes R.  Returns both orientations and
    the risk saved by choosing the better one.
    """
    p.validate()
    sig = p.sigma_vec()
    a, b = sig[: p.K1], sig[p.K1 :]

    as_is = risk(p).R
    flipped = risk(
        p.replace(
            K1=p.K2,
            K2=p.K1,
            sigma=np.concatenate([b, a]).tolist(),
            depth_ratio=np.concatenate(
                [p.depth_vec()[p.K1 :], p.depth_vec()[: p.K1]]
            ).tolist(),
        )
    ).R

    return {
        "R_leg1_first": as_is,
        "R_leg2_first": flipped,
        "R_saved": abs(as_is - flipped),
        "execute_first": "leg1" if as_is <= flipped else "leg2",
        "sum_sigma_leg1": float(a.sum()),
        "sum_sigma_leg2": float(b.sum()),
    }
