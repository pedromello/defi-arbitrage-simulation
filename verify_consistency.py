"""Check that `xchain_risk` agrees with the original simulation scripts.

The scripts in this repository model R_time in *seconds* with G_expected as a
fractional margin; `xchain_risk` models the full R = R_C + R_CC in *blocks*
with G_expected in USD.  They are the same model in different units, so they
must agree when placed on common ground.

Run:  python verify_consistency.py
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # the original scripts build figures on import/run

import numpy as np

from cross_chain_risk_comb import run_combined_analysis
from xchain_risk import RiskParams, risk

TOL = 1e-6


def main() -> int:
    # --- run the original combined simulation at its documented baseline ---
    sim = run_combined_analysis()          # defaults: T~Exp(3), dT~Exp(2),
    r_time = sim["R_time"]                 # sigma_sum=0.005, tau=0.001, p_e=0.02
    r_cc = sim["R_cc"]

    mean_T = float(sim["T"].mean())
    mean_dT = float(sim["delta_T"].mean())
    mean_T2 = float(sim["T2"].mean())

    # --- the same configuration expressed for xchain_risk ---
    # One swap per chain; all pool volatility sits on the destination (leg-2)
    # chain, matching sigma_k_sum in the original; no slippage term, since the
    # original does not model price impact.  Time unit is seconds here.
    def analytic(T: float, T2: float) -> float:
        p = RiskParams(
            K1=1, K2=1, T=T, T2=T2,
            sigma=[0.0, 0.005], depth_ratio=0.0,
            tau=0.001, p_e=0.02, l1=1.0, l3=1.0,
        )
        b = risk(p)
        return b.price_CC + b.competition_CC

    # 1. Nominal parameters -> the documented closed form.
    nominal = analytic(3.0, 5.0)
    expected_nominal = (5.0 - 3.0) * 0.005 + 5.0 * 0.001
    assert abs(nominal - expected_nominal) < TOL, (nominal, expected_nominal)

    # 2. Feeding the simulation's OWN sampled means into the closed form must
    #    reproduce its Monte Carlo mean -- R_time is linear in T and T2, so
    #    E[R_time] = R_time(E[T], E[T2]) exactly, up to float error.
    from_sampled = analytic(mean_T, mean_T2)
    mc_mean = float(r_time.mean())
    assert abs(from_sampled - mc_mean) < 1e-9, (from_sampled, mc_mean)

    # 3. The failure term must match: R_cc - R_time == 2 * p_e everywhere.
    assert np.allclose(r_cc - r_time, 2 * 0.02), "R_fail is not 2*p_e"

    # 4. xchain_risk's R_CC on the sampled means equals the simulation's E[R_cc].
    p_full = RiskParams(
        K1=1, K2=1, T=mean_T, T2=mean_T2, sigma=[0.0, 0.005],
        depth_ratio=0.0, tau=0.001, p_e=0.02,
    )
    assert abs(risk(p_full).R_CC - float(r_cc.mean())) < 1e-9

    print(f"original scripts   E[T]={mean_T:.4f}  E[dT]={mean_dT:.4f}  E[T2]={mean_T2:.4f}")
    print(f"                   E[R_time]={mc_mean:.7f}   E[R_cc]={r_cc.mean():.7f}")
    print(f"xchain_risk        R_time  ={from_sampled:.7f}   R_CC   ={risk(p_full).R_CC:.7f}")
    print(f"                   (nominal T=3, T2=5): R_time={nominal:.7f}")
    print("\nall consistency checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
