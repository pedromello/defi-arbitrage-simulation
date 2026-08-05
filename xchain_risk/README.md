# xchain_risk

The cross-chain arbitrage risk decay factor **R** of Mazor & Rottenstreich
(IEEE TNSM, Jan 2026), Section VI — implemented, parameterised, and paired with
a Monte Carlo that plays out the same arbitrages trade by trade.

`R` is a multiplicative haircut on expected revenue, not a statistical error:

```
net expected revenue = (1 − R) · G_expected
```

See `../RISK_METRIC.md` for the full derivation, calibration, and findings.

## Run the whole study

```bash
python -m xchain_risk.run --config xchain_risk/config.yaml --out results/
```

Writes six CSVs plus `manifest.json` (config echo, versions, seeds) into
`results/`. Nothing is hardcoded in `run.py` — the scenario set, the sweeps,
the grid, and every parameter live in `config.yaml`. To change the study, edit
the config.

Override trial count or seed without touching the config:

```bash
python -m xchain_risk.run --config xchain_risk/config.yaml --n-trials 200000 --seed 7
```

## Use it as a library

```python
from xchain_risk import RiskParams, risk, simulate_execution, sweep
from xchain_risk.scenarios import PRESETS, cross_chain

b = risk(PRESETS["cross-chain baseline"])
b.R, b.R_C, b.R_CC        # 0.412, 0.198, 0.213
b.as_dict()               # all six terms of eqs. (2)–(3)

# one custom configuration
p = cross_chain(sigma=0.006, tau=0.01, p_e=0.10, T2=40.0)
risk(p).R

# Monte Carlo on the same parameters
out = simulate_execution(p, G_expected=100.0, gas_usd=0.68, n_trials=50_000)
out.summary()             # mean/median PnL, prob_profit, R_simulated vs R_analytic

# two-way sweep, analytic + simulated in one tidy frame
sweep(p, {"p_e": [0.0, 0.05, 0.2], "T2": [12.0, 30.0, 60.0]})
```

## Layout

| file | role |
|---|---|
| `model.py` | the metric: `RiskParams`, `risk()`, `net_revenue()`, `breakeven_revenue()`, `better_ordering()`, CPMM mechanics |
| `sim.py` | Monte Carlo execution simulator, `sweep()`, `scenario_frame()` |
| `scenarios.py` | presets calibrated to the paper; every constant tagged `[paper]` or `[assumed]` |
| `run.py` | pipeline entry point — config in, CSVs out |
| `config.yaml` | the entire study definition |

## Two places this goes beyond the paper

Both are switchable and flagged in the code:

1. **`f_k(V)`** — the paper leaves the slippage function unspecified.
   `model.cpmm_slippage` derives `f_k(V) = v/(1+v)` from the constant-product
   bonding curve of Section II, where `v` is trade size over pool reserve.
2. **Time exponent on price drift** — the paper writes the term linear in `T`.
   `RiskParams.vol_time_exp` defaults to `1.0` (the paper's form); set `0.5`
   for the diffusion reading.

## Known bias in R (do not remove — it is the paper's form)

The ablation stage quantifies which terms of R are honest. Slippage (1.11×) and
non-atomicity (1.06×) charge close to what a simulated arbitrageur loses. The
competition term over-charges ~3.5× (it assesses `τ·(T+T₂)` when the race is
only lost during `T`, and linearises `1−e^{−τT}`). The price-drift term charges
0.204 against a measured mean cost of −0.001 ± 0.001, because symmetric drift
widens the outcome spread without shifting its mean.

R is therefore a **conservative screening score**, not an unbiased revenue
forecast. It is kept exactly as published; `results/ablation.csv` documents the
gap.
