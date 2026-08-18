# Cross-Chain Arbitrage Risk & Sensitivity Simulations

This repository implements quantitative models and simulations based on the empirical study **"Cross-chain Arbitrage in Decentralized Exchanges: An Empirical Study and Risk Analysis"** by Mazor and Rottenstreich. 

In decentralized finance, a primary risk of cross-chain arbitrage is **non-atomicity**. Unlike single-chain swaps, cross-chain swaps require sequential transaction execution across unsynchronized blockchains. If the first transaction succeeds, the arbitrage capital is exposed to market volatility during the **Execution Gap ($\Delta T$)** before the second transaction confirms.

> **New:** the `xchain_risk/` package generalises these scripts into a
> config-driven pipeline covering the **full** metric `R = R_C + R_CC` (the
> scripts below model `R_CC` only), and pairs the closed form with a Monte
> Carlo that plays out individual arbitrage attempts. See
> [section 5](#5-the-xchain_risk-pipeline-full-r--r_c--r_cc) and
> [`RISK_METRIC.md`](RISK_METRIC.md). The two implementations are verified to
> agree — run `python verify_consistency.py`.

---

## 1. The Restructured Model Architecture

To maximize modularity and isolate risk vectors, this repository is organized into **three distinct scripts**:

1. **`cross_chain_arbitrage_sim.py`**: Focuses purely on the **Time-dependent Latency Risk ($R_{time}$)** using a Monte Carlo simulation.
2. **`pe_sensitivity_analysis.py`**: Performs a sensitivity analysis on the isolated **Execution Failure Risk ($R_{fail} = 2 \cdot p_e$)** independent of block arrival latency.
3. **`cross_chain_risk_comb.py`**: Merges both time-dependent latency risks and execution failure risks to evaluate the total **Cross-Chain Risk Overhead ($R_{CC}$)**.

The unified mathematical model for combined risk is:

$$R_{CC} = R_{time} + R_{fail} = R_{time} + 2 \cdot p_e$$

Where:

$$R_{time} = \lambda_1 \cdot (T_2 - T) \cdot \sum_{k=K_1+1}^{K_1+K_2}\sigma_k + \lambda_3 \cdot T_2 \cdot \tau$$

And:
- **$T$**: Time to execute the first transaction (source chain - BNB Chain).
- **$T_2$**: Total time to execute both transactions ($T_2 \ge T$).
- **$T_2 - T$**: The Execution Gap ($\Delta T$) on the destination chain (Polygon).
- **$\sum \sigma_k$**: Combined volatility of the target liquidity pools on the destination chain.
- **$\tau$**: Competition/front-running risk per time unit (representing gas wars and MEV decay).
- **$p_e$**: Probability of second-leg execution failure (due to chain reorgs, slippage bounds, or gas spikes).
- **$\lambda_1, \lambda_3$**: Sensitivity weights scaling volatility and competition risk.

---

## 2. Simulations & Analysis Details

### I. Latency Time Risk (`cross_chain_arbitrage_sim.py`)
This script simulates the stochastic arrival of blockchain blocks to model execution gaps and calculate the time-dependent risk overhead ($R_{time}$) across $10,000$ iterations.
- **Statistical Logic**: Blockchain block arrival times are modeled as independent events via a Poisson process; hence, block inter-arrival times follow an **Exponential distribution**.
  - BNB Chain execution time ($T$) is generated with a baseline mean of $3.0\text{s}$.
  - Polygon confirmation gap ($\Delta T$) is generated with a baseline mean of $2.0\text{s}$.
- **Outputs**:
  - **Expected Time Risk $E[R_{time}]$**: The mean time-dependent penalty across all runs.
  - **95% Value at Risk (VaR)**: The 95th percentile of the risk distribution, representing the top 5% worst-case execution gap scenarios.
  - **Visualization**: A histogram showing the distribution of $R_{time}$ overlaid with a smooth **Kernel Density Estimate (KDE)**. Saved as `r_time_distribution.png`.

### II. Isolated Failure Risk Sensitivity (`pe_sensitivity_analysis.py`)
This script evaluates the impact of the second leg's failure probability ($p_e$) on profitability, isolating $R_{fail} = 2 \cdot p_e$ and ignoring latency risks.
- **Analysis**: Using an expected gross profit margin ($G_{expected} = 0.06$ or $6\%$), it evaluates $p_e$ from $0\%$ to $5\%$ across $1,000$ steps to determine the isolated viability threshold.
- **Outputs**:
  - **Wipeout Threshold ($p_e^*$)**: The isolated failure rate where failure risk equals the gross margin:
    $$p_e^* = \frac{G_{expected}}{2} = 3.0\%$$
  - **Visualization**: A sensitivity line chart showing $R_{fail}$ as a function of $p_e$, coloring the under-curve regions green (Profitable Zone) and red (Unprofitable Zone). Saved as `pe_sensitivity_analysis.png`.

### III. Combined Cross-Chain Risk (`cross_chain_risk_comb.py`)
This script dynamically integrates both components. It imports the `CrossChainArbitrageSimulator` to compute the stochastic $R_{time}$ array, adds the failure risk component ($2 \cdot p_e$), and evaluates total risk.
- **Analysis**: Combining the expected latency risk $E[R_{time}] \approx 1.5155\%$ and the $G_{expected} = 6.0\%$ revenue constraint, the combined wipeout threshold is:
  $$p_e^* = \frac{G_{expected} - E[R_{time}]}{2} \approx 2.242\%$$
- **Outputs**:
  - **Expected Combined Risk $E[R_{CC}]$**: The expected total risk penalty across all runs (~5.52% at baseline $p_e=2\%$).
  - **Combined 95% VaR**: The 95th percentile of the total risk distribution (~7.98% at baseline $p_e=2\%$).
  - **Visualization**: A histogram showing the distribution of the combined risk overhead $R_{CC}$ with KDE, highlighting $E[R_{CC}]$, 95% VaR, and the static failure penalty $R_{fail}$. Saved as `r_cc_combined_distribution.png`.

---

## 3. Getting Started

### Prerequisites
Make sure you have Python 3 installed. The simulations require the following dependencies:
- `numpy`
- `scipy`
- `matplotlib`

### Installation
You can install the dependencies via pip:
```bash
pip install numpy scipy matplotlib
```

### Running the Simulations

1. **Run the Monte Carlo block-arrival simulation**:
   ```bash
   python cross_chain_arbitrage_sim.py
   ```
   *This outputs time-risk metrics to the console and saves the distribution chart as `r_time_distribution.png`.*

2. **Run the standalone failure risk sensitivity analysis**:
   ```bash
   python pe_sensitivity_analysis.py
   ```
   *This prints the isolated failure risk threshold to the console and saves the sensitivity chart as `pe_sensitivity_analysis.png`.*

3. **Run the combined cross-chain risk simulator**:
   ```bash
   python cross_chain_risk_comb.py
   ```
   *This runs the Monte Carlo simulator internally, adds the $2\cdot p_e$ failure penalty, prints the combined expected risk and VaR metrics, and saves the plot as `r_cc_combined_distribution.png`.*

---

## 4. Empirical Baseline Results

Under the baseline parameters defined in the study:

| Parameter / Metric                           | Baseline Input        | Simulation Result                        |
| :------------------------------------------- | :-------------------- | :--------------------------------------- |
| **BNB Chain Block Time Mean**                | $3.0\text{ s}$        | -                                        |
| **Polygon Block Time Mean**                  | $2.0\text{ s}$        | -                                        |
| **Target Pool Volatility ($\sum \sigma_k$)** | $0.005$               | -                                        |
| **Competition Decay ($\tau$)**               | $0.001\text{ s}^{-1}$ | -                                        |
| **Expected Time Risk $E[R_{time}]$**         | -                     | **`0.01516` (~1.52%)**                   |
| **Isolated Wipeout Threshold ($p_e^*$)**     | -                     | **`3.000%`** (at $G_{expected} = 6.0\%$) |
| **Expected Combined Risk $E[R_{CC}]$**       | -                     | **`0.05516` (~5.52%)** (at $p_e = 2\%$)  |
| **Combined 95% Value at Risk (VaR)**         | -                     | **`0.07983` (~7.98%)** (at $p_e = 2\%$)  |
| **Combined Wipeout Threshold ($p_e^*$)**     | -                     | **`2.242%`** (at $G_{expected} = 6.0\%$) |

### Visualizations

#### 1. Monte Carlo $R_{time}$ Distribution
The distribution showcases the stochastic latency risk from block desynchronization, with the 5% tail risk highlighted in red.
![Monte Carlo R_time Distribution](r_time_distribution.png)

#### 2. Isolated $R_{fail}$ Sensitivity
The chart shows the transition of trade viability as second-leg execution failures increase, ignoring latency risks.
![Isolated Sensitivity Plot](pe_sensitivity_analysis.png)

#### 3. Combined $R_{CC}$ Risk Distribution
The final risk distribution combining the stochastic latency risk and the baseline failure penalty.
![Combined Risk Distribution](r_cc_combined_distribution.png)

---

## 5. The `xchain_risk` Pipeline (full $R = R_C + R_{CC}$)

The three scripts above isolate the cross-chain overhead $R_{CC}$. The
`xchain_risk/` package implements the **complete** Section VI metric — adding
the single-chain component $R_C$ that those scripts omit — and replaces the
hardcoded-baseline pattern with a config-driven run.

$$R_C = \lambda_1 \cdot T \cdot \sum_{k=1}^{K}\sigma_k \;+\; \lambda_2 \cdot \sum_{k=1}^{K} f_k(V) \;+\; \lambda_3 \cdot T \cdot \tau$$

### Running it

```bash
python -m xchain_risk.run --config xchain_risk/config.yaml --out results/
```

One YAML file defines the entire study — scenarios, sweeps, grid, revenue
bands. Six tidy CSVs plus `manifest.json` (config echo, versions, seeds) come
out. Verified bit-for-bit reproducible across runs.

| output | contents |
| :--- | :--- |
| `results/scenarios.csv` | all six terms, $R_C$, $R_{CC}$, $R$, Monte Carlo summary, breakeven revenue |
| `results/sweeps.csv` | one-at-a-time sensitivity |
| `results/grid.csv` | two-way $p_e \times T_2$ grid |
| `results/ordering.csv` | leg-ordering comparison |
| `results/viability.csv` | revenue band × scenario viability |
| `results/ablation.csv` | per-term formula-vs-simulation deltas with standard errors |

### Consistency with the original scripts

`verify_consistency.py` asserts the two implementations are the same model in
different units (seconds/fractional margin vs blocks/USD). Feeding the original
simulation's own sampled means into the closed form reproduces its Monte Carlo
result to nine decimals:

```
original scripts   E[T]=2.9325  E[dT]=2.0371  E[T2]=4.9696
                   E[R_time]=0.0151549   E[R_cc]=0.0551549
xchain_risk        R_time  =0.0151549   R_CC   =0.0551549
```

### Key findings

**Cross-chain overhead dominates.** The same arbitrage costs $R = 0.154$ on one
chain and $R = 0.412$ across two. In seven of eight cross-chain scenarios more
than half of $R$ comes from $R_{CC}$; where pools are stable it is 72%.

![Risk anatomy](fig1_risk_anatomy.png)

**Execution ordering is free.** Only leg-2 pools are charged the extra
$(T_2 - T)\sigma_k$ exposure, so orienting the cycle to put volatile pools in
leg 1 drops $R$ from $0.820$ to $0.616$ — $\Delta R = 0.204$ from sequencing
alone. No effect when both legs have equal volatility.

**Two terms of $R$ over-charge.** Switching off one risk source at a time and
comparing the formula's drop against the simulation's (200,000 trials each):

| risk source removed | $\Delta R$ formula | $\Delta R$ simulated | over-charge |
| :--- | ---: | ---: | ---: |
| slippage | 0.040 | 0.036 ± 0.001 | 1.11× |
| leg-2 failure ($p_e$) | 0.100 | 0.095 ± 0.001 | 1.06× |
| competition ($\tau$) | 0.068 | 0.019 ± 0.001 | **3.55×** |
| price drift ($\sigma$) | 0.204 | −0.001 ± 0.001 | **no measurable effect** |

Slippage and non-atomicity are sound. The competition term assesses
$\tau(T + T_2)$ although the race can only be lost during $T$ — once leg 1
lands the opportunity is captured. The price-drift term charges 0.204 against a
measured mean cost indistinguishable from zero, because symmetric drift widens
the outcome *spread* without shifting its *mean*.

$R$ is therefore a **conservative screening score**, not an unbiased revenue
forecast. It is kept exactly as published; `results/ablation.csv` documents the
gap.

![Sensitivity sweeps](fig2_sensitivity.png)

**No single trade returns the risk-adjusted expectation.** Realised PnL is
trimodal — full loss, minus-gas, or near-full success — and $(1-R)G$ falls in
the empty gap between the modes. At baseline $R$ predicts 58.8 USD on a 100 USD
opportunity while the median outcome is 95.1 USD and 92.8% of attempts profit.
$R$ describes the long-run average of a large book of attempts, never a single
trade.

![Arbitrageur view](fig3_arbitrageur_view.png)

### Two extensions beyond the paper

Both switchable, both flagged in `model.py`:

1. **$f_k(V)$** — the paper leaves the slippage function unspecified.
   `model.cpmm_slippage` derives $f_k(V) = v/(1+v)$ from the constant-product
   bonding curve, with $v$ = trade size / pool reserve.
2. **Time exponent on price drift** — the paper writes the term linear in $T$;
   `RiskParams.vol_time_exp` defaults to `1.0` (the paper's form), set `0.5`
   for the diffusion reading.

### Caveats

Every $\sigma_k$, $\tau$, and $p_e$ is assumed, not measured — the paper does
not report them. Scenario *rankings* are robust; absolute $R$ values are only
as good as those assumptions. All live in `config.yaml`.

### 5.1 `R_C` decomposition and trading intuition

`RISK_METRIC.md` §10 decomposes the single-chain component the same way §6
decomposes the cross-chain one, with a practitioner reading of each result:

- **`R_C`'s own terms are sound.** Slippage over-charges by 1.03×, competition
  by 1.04×, against 200k-trial Monte Carlo. The 3.55× competition over-charge
  seen cross-chain is entirely an `R_CC` defect — `l3·T2·τ` charges a race that
  cannot be lost once leg 1 lands.
- **One-at-a-time ablation is valid here.** A full 2³ factorial puts the
  mechanism interaction at −2.5%.
- **The `σ` term is a tail charge in a mean's slot.** It has no resolvable
  effect on mean PnL, but what it charges tracks the 5th-percentile shortfall
  with `R² = 1.00000` through the origin. It belongs in a VaR channel, not in
  `R`.
- **`R` alone cannot rank opportunities.** Two scenarios with nearly the same
  `R` (0.461 vs 0.472) differ in loss probability by 2.3% vs 28.8%. The term
  mix is what distinguishes them.
- **Latency is the top lever in 6 of 7 scenarios** because `T` appears in two
  of the three terms. The exception is thin liquidity, where trade size
  dominates.
- **Optimal size is scale-free:** `V* ≈ (m/2K)·L`, with profit
  `≈ m²L/(4K) − gas`. Profit scales as the *square* of the edge.

Reproduce: `PYTHONPATH=. python -m xchain_risk.run --config
xchain_risk/config.yaml --out results` plus the tables listed in
`RISK_METRIC.md` §8. Unit conventions are pinned by
`PYTHONPATH=. python -m xchain_risk.test_units`.
