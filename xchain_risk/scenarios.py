"""Scenario presets calibrated to the paper's measured quantities.

Every constant below that comes from the TNSM paper is tagged [paper]; every
constant that is an assumption of this simulation is tagged [assumed] and is
the thing to vary when you disagree with it.

Measured values used
--------------------
[paper] mean cross-chain arbitrage duration: 11.34 blocks
[paper] 118,127 opportunities lasted more than 60 blocks
[paper] mean duration by revenue band: 5.09 blocks for 100-999 USD
[paper] average PancakeSwap transaction fee: 0.36 USD (all swap counts)
        1 swap 0.30, 2 swaps 0.42, 3 swaps 0.68
[paper] average QuickSwap transaction fee, 3 swaps: 0.035 USD
[paper] commission: PancakeSwap 0.25%, QuickSwap 0.30%
[paper] block times: BNB Chain 3 s, Polygon 2 s
[paper] revenue bands: 0.1-0.419 | 0.42-1.89 | 1.9-99.9 | 100-999.9 | 1000+
[paper] cross-chain cycles use at most 2 swaps per exchange (K1, K2 <= 2)
[paper] DAI/USDT stayed within 0.99-1.01 across both DEXs for most of the month
"""

from __future__ import annotations

from .model import RiskParams

# --- measured constants -----------------------------------------------------
MEAN_DURATION_BLOCKS = 11.34          # [paper]
MEAN_DURATION_HIGH_REV_BLOCKS = 5.09  # [paper] 100-999 USD band
GAS_PANCAKESWAP_USD = 0.36            # [paper] average over all transactions
GAS_PANCAKESWAP_3SWAP_USD = 0.68      # [paper]
GAS_QUICKSWAP_3SWAP_USD = 0.035       # [paper]
FEE_PANCAKESWAP = 0.0025              # [paper]
FEE_QUICKSWAP = 0.0030                # [paper]
BLOCK_SECONDS_BNB = 3.0               # [paper]
BLOCK_SECONDS_POLYGON = 2.0           # [paper]

REVENUE_BANDS = {                     # [paper], USD
    "0.1-0.419": (0.1, 0.419),
    "0.42-1.89": (0.42, 1.89),
    "1.9-99.9": (1.9, 99.9),
    "100-999.9": (100.0, 999.9),
    "1000+": (1000.0, 10877.0),       # [paper] largest observed: 10,877 USD
}

# --- assumed constants ------------------------------------------------------
# Per-block volatility of a pool's exchange rate.  Anchored on the stablecoin
# observation: DAI/USDT stayed inside +/-1% over the month, so a stable pool's
# per-block sigma is small; volatile alt pools are given an order of magnitude
# more.  Vary these first -- R is most sensitive to them via T2.
SIGMA_STABLE_POOL = 0.0008            # [assumed] per block
SIGMA_MAJOR_POOL = 0.0030             # [assumed]
SIGMA_VOLATILE_POOL = 0.0120          # [assumed] thin alt pool

TAU_QUIET = 0.002                     # [assumed] competitor arrivals per block
TAU_CONTESTED = 0.030                 # [assumed] heavily botted opportunity

P_E_LOW = 0.01                        # [assumed] leg-2 failure probability
P_E_TYPICAL = 0.05                    # [assumed]
P_E_CONGESTED = 0.20                  # [assumed]

DEPTH_DEEP = 0.001                    # [assumed] trade = 0.1% of reserve
DEPTH_TYPICAL = 0.010                 # [assumed] 1%
DEPTH_THIN = 0.080                    # [assumed] 8% -- the BUSD-shortage case


def single_chain(K: int = 3, **kw) -> RiskParams:
    """An arbitrage wholly on one chain: no second leg, so R_CC vanishes.

    Implemented as K1 = K, K2 = 0 with T2 = T, which zeroes the (T2 - T) term
    but still charges l3 * T * tau twice.  That double-charge is an artefact
    of reading eq. (3) with K2 = 0, so we cancel it by halving tau's weight
    l3 -- giving exactly the single-chain expression of eq. (2).
    """
    base = dict(
        K1=K, K2=0,
        T=MEAN_DURATION_BLOCKS, T2=MEAN_DURATION_BLOCKS,
        sigma=SIGMA_MAJOR_POOL, depth_ratio=DEPTH_TYPICAL,
        tau=TAU_QUIET, p_e=0.0, l3=0.5,
        label="single-chain",
    )
    base.update(kw)
    return RiskParams(**base)


def cross_chain(**kw) -> RiskParams:
    """Baseline 4-cycle cross-chain arbitrage, 2 swaps per chain."""
    base = dict(
        K1=2, K2=2,
        T=MEAN_DURATION_BLOCKS, T2=2 * MEAN_DURATION_BLOCKS,
        sigma=SIGMA_MAJOR_POOL, depth_ratio=DEPTH_TYPICAL,
        tau=TAU_QUIET, p_e=P_E_TYPICAL,
        label="cross-chain",
    )
    base.update(kw)
    return RiskParams(**base)


PRESETS: dict[str, RiskParams] = {
    "single-chain (3 swaps)": single_chain(),
    "cross-chain baseline": cross_chain(),
    "cross-chain, stable pools": cross_chain(
        sigma=SIGMA_STABLE_POOL, depth_ratio=DEPTH_DEEP,
        label="cross-chain, stable pools",
    ),
    "cross-chain, thin liquidity": cross_chain(
        depth_ratio=DEPTH_THIN, label="cross-chain, thin liquidity",
    ),
    "cross-chain, contested": cross_chain(
        tau=TAU_CONTESTED, label="cross-chain, contested",
    ),
    "cross-chain, congested (high p_e)": cross_chain(
        p_e=P_E_CONGESTED, label="cross-chain, congested (high p_e)",
    ),
    "cross-chain, volatile alt leg": cross_chain(
        sigma=[SIGMA_MAJOR_POOL, SIGMA_MAJOR_POOL,
               SIGMA_VOLATILE_POOL, SIGMA_VOLATILE_POOL],
        label="cross-chain, volatile alt leg",
    ),
    "cross-chain, slow leg 2 (60 blocks)": cross_chain(
        T2=60.0, label="cross-chain, slow leg 2 (60 blocks)",
    ),
    "cross-chain, simultaneous (Fig. 11b)": cross_chain(
        T2=MEAN_DURATION_BLOCKS, p_e=P_E_CONGESTED,
        label="cross-chain, simultaneous (Fig. 11b)",
    ),
}
