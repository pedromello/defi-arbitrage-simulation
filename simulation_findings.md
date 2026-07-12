# Cross-Chain Arbitrage Risk: Simulation Findings

This document summarizes the insights and financial implications derived from three Monte Carlo simulations modeling the expected time-dependent cross-chain risk ($R_{time}$).

The base theoretical model formulates cross-chain execution risk as:
$R_{time} = \lambda_1 \cdot \Delta T \cdot \sigma_{k,sum} + \lambda_3 \cdot T_2 \cdot \tau$

Where:
* **$\Delta T$**: Execution gap on the destination chain.
* **$T_2$**: Total time to execute both legs of the cross-chain arbitrage.
* **$\sigma_{k,sum}$**: Combined volatility risk on the destination chain.
* **$\tau$**: Competition (front-running) risk factor.
* **$\lambda_1, \lambda_3$**: Sensitivity weights for volatility and competition, respectively.

---

## 1. Pool Volatility Simulation ($\sigma_k$ Variance)

**Finding:** The expected risk $E[R_{time}]$ scales **strictly linearly** with pool volatility ($\sigma_k$). However, the risk does not start at zero; it has a y-intercept dictated by the baseline competition risk ($\lambda_3 \cdot E[T_2] \cdot \tau$).

**Intuition & Strategy:**
* **Predictable Scaling:** Arbitrageurs can scale their safety margins (minimum gross profit thresholds) linearly with observed pool volatility.
* **Minimum Viable Spread:** Because of the fixed "competition risk" intercept, tiny arbitrage spreads on low-volatility pools are fundamentally unviable. There is a structural floor to cross-chain risk that cannot be bypassed, meaning bots should ignore spreads that fall below this baseline threshold.

---

## 2. Multi-Hop Routing Complexity ($K_2$ Variance)

**Definition:** $K_2$ represents the number of swaps (hops) the user intends to execute on the second chain to complete their arbitrage loop.

**Finding:** Because the user interacts with $K_2$ different pools on the second chain, they are exposed to the independent volatility and price movements of all $K_2$ pools during the bridge delay ($\Delta T$). Consequently, the expected risk $E[R_{time}]$ grows **linearly** with the number of swaps ($K_2$).

**Intuition & Strategy:**
* **Routing Path Penalty:** Every additional swap hop acts as a direct multiplier to the volatility risk penalty. 
* **Favoring Simplicity:** Arbitrage bots must heavily favor shorter routing paths. If an opportunity requires a highly complex, 4-hop routing path ($K_2 = 4$) to extract maximum theoretical value, the expected cross-chain risk might eclipse the expected profit. In many cases, a simpler, slightly less optimal 1-hop path will yield a higher risk-adjusted expected value (EV) than a complex multi-hop path.

---

## 3. Risk Weighting Heatmap ($\lambda_1$ vs $\lambda_3$)

**Finding:** The expected risk forms a smooth, linear gradient across the 2D plane of $\lambda_1$ and $\lambda_3$. Under baseline parameters, the risk is significantly more sensitive to $\lambda_1$ (volatility factor) than to $\lambda_3$ (competition factor).

**Intuition & Strategy:**
The differing sensitivities dictate specific infrastructural optimizations for MEV bots:
1. **Mitigating Volatility ($\lambda_1$):** Because risk is highly sensitive to volatility, arbitrageurs must minimize the execution gap $\Delta T$. This means paying premium gas fees and utilizing the fastest possible RPCs on the destination chain to secure the execution immediately after the bridge completes.
2. **Mitigating Competition ($\lambda_3$):** To combat competition and front-running risk, bots must minimize exposure over the total time $T_2$. This is best achieved by utilizing private mempools (e.g., Flashbots, MEV-Blocker) on the origin chain to hide the initial transaction and reduce the visible window for competitors.
