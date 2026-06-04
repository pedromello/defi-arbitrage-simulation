# Cross-Chain Arbitrage Risk & Sensitivity Simulations

This repository implements quantitative models and simulations based on the empirical study **"Cross-chain Arbitrage in Decentralized Exchanges: An Empirical Study and Risk Analysis"** by Mazor and Rottenstreich. 

In decentralized finance, a primary risk of cross-chain arbitrage is **non-atomicity**. Unlike single-chain swaps, cross-chain swaps require sequential transaction execution across unsynchronized blockchains. If the first transaction succeeds, the arbitrage capital is exposed to market volatility during the **Execution Gap ($\Delta T$)** before the second transaction confirms.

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
