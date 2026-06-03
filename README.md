# Cross-Chain Arbitrage Risk & Sensitivity Simulations

This repository implements quantitative models and simulations based on the empirical study **"Cross-chain Arbitrage in Decentralized Exchanges: An Empirical Study and Risk Analysis"** by Mazor and Rottenstreich. 

In decentralized finance, a primary risk of cross-chain arbitrage is **non-atomicity**. Unlike single-chain swaps, cross-chain swaps require sequential transaction execution across unsynchronized blockchains. If the first transaction succeeds, the arbitrage capital is exposed to market volatility during the **Execution Gap ($\Delta T$)** before the second transaction confirms.

---

## 1. The Mathematical Model

The **Cross-Chain Risk Overhead ($R_{CC}$)** is a dimensionless scalar representing the expected penalty applied to gross arbitrage revenue:

$$R_{CC} = \lambda_1 \cdot (T_2 - T) \cdot \sum_{k=K_1+1}^{K_1+K_2}\sigma_k + \lambda_3 \cdot T_2 \cdot \tau + 2 \cdot p_e$$

Where:
* **$T$**: Time to execute the first transaction (source chain - BNB Chain).
* **$T_2$**: Total time to execute both transactions ($T_2 \ge T$).
* **$T_2 - T$**: The Execution Gap ($\Delta T$) on the destination chain (Polygon).
* **$\sum \sigma_k$**: Combined volatility of the target liquidity pools on the destination chain.
* **$\tau$**: Competition/front-running risk per time unit (representing gas wars and MEV decay).
* **$p_e$**: Probability of second-leg execution failure (due to chain reorgs, slippage bounds, or gas spikes).
* **$\lambda_1, \lambda_3$**: Sensitivity weights scaling volatility and competition risk.

---

## 2. Simulations Overview

### I. Monte Carlo Block-Time Desynchronization (`cross_chain_arbitrage_sim.py`)
This script simulates the stochastic arrival of blockchain blocks to model execution gaps and calculate overall risk overhead across $10,000$ iterations.
* **Statistical Logic**: Blockchain block arrival times are modeled as independent events via a Poisson process; hence, block inter-arrival times follow an **Exponential distribution**.
  * BNB Chain execution time ($T$) is generated with a baseline mean of $3.0\text{s}$.
  * Polygon confirmation gap ($\Delta T$) is generated with a baseline mean of $2.0\text{s}$.
* **Outputs**:
  * **Expected Risk Penalty $E[R_{CC}]$**: The mean scalar penalty across all runs.
  * **95% Value at Risk (VaR)**: The 95th percentile of the risk overhead distribution, representing worst-case execution gap scenarios (the top 5% tail risk).
  * **Visualization**: A histogram showing the distribution of $R_{CC}$ overlaid with a smooth **Kernel Density Estimate (KDE)** fitted using SciPy, highlighting the expected value and 95% VaR threshold.

### II. Reorg & Gas Failure Sensitivity Analysis (`pe_sensitivity_analysis.py`)
Because the failure probability ($p_e$) is multiplied by $2$ in the $R_{CC}$ model (accounting for both lost opportunity cost and direct capital loss on gas/slippage), it represents the most severe risk penalty.
* **Logic**: We isolate $p_e$ by setting time risks to a static constant ($R_{time} = 0.025$ or $2.5\%$) and assume a gross expected profit margin ($G_{expected} = 0.06$ or $6\%$). We evaluate $p_e$ from $0\%$ to $5\%$ across $1,000$ steps to determine the viability threshold.
* **Outputs**:
  * **Wipeout Threshold ($p_e^*$)**: The exact failure rate where the risk overhead equals the gross margin:
    $$p_e^* = \frac{G_{expected} - R_{time}}{2} = 1.75\%$$
  * **Visualization**: A sensitivity line chart showing $R_{CC}$ as a function of $p_e$ with a horizontal line for the profit margin. It colors the under-curve regions green (Profitable Zone) and red (Unprofitable Zone).

---

## 3. Getting Started

### Prerequisites
Make sure you have Python 3 installed. The simulations require the following dependencies:
* `numpy`
* `scipy`
* `matplotlib`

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
   * *This will output the statistical metrics to the console and save the distribution chart as `r_cc_distribution.png`.*

2. **Run the $p_e$ failure sensitivity analysis**:
   ```bash
   python pe_sensitivity_analysis.py
   ```
   * *This will print the viability threshold analysis to the console and save the sensitivity chart as `pe_sensitivity_analysis.png`.*

---

## 4. Empirical Baseline Results

Under the baseline parameters defined in the study:

| Parameter / Metric | Baseline Input | Simulation Result |
| :--- | :--- | :--- |
| **BNB Chain Block Time Mean** | $3.0\text{ s}$ | - |
| **Polygon Block Time Mean** | $2.0\text{ s}$ | - |
| **Target Pool Volatility ($\sum \sigma_k$)** | $0.005$ | - |
| **Competition Decay ($\tau$)** | $0.001\text{ s}^{-1}$ | - |
| **Leg-2 Failure Rate ($p_e$)** | $2.0\%$ | - |
| **Expected Risk Penalty $E[R_{CC}]$** | - | **`0.05515` (~5.52%)** |
| **95% Value at Risk (VaR)** | - | **`0.07983` (~7.98%)** |
| **Profit Wipeout Threshold ($p_e^*$)** | - | **`1.750%`** |

### Visualizations

#### 1. Monte Carlo $R_{CC}$ Distribution
The distribution showcases a long tail representing rare but severe execution delays. The red shaded region is the worst 5% tail risk.
![Monte Carlo R_cc Distribution](r_cc_distribution.png)

#### 2. $p_e$ Profitability Sensitivity
The chart shows the transition of trade viability as second-leg execution failures increase. If the network reorg/failure rate exceeds $1.75\%$, the strategy is mathematically unprofitable.
![Sensitivity Analysis Plot](pe_sensitivity_analysis.png)