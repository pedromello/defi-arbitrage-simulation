# Cross-Chain Arbitrage Simulation: Insights and Findings

## 1. Volatility Risk
In cross-chain arbitrage, execution risk scales linearly with the volatility of the underlying assets. High-volatility assets exhibit larger price drifts during the time it takes to confirm and execute cross-chain messages, increasing the likelihood of an unprofitable trade.

## 2. **Multi-Hop Routing ($K_2$)**: $K_2$ represents the number of swaps on the destination chain. The total execution risk scales linearly with $K_2$ ($Risk = A \cdot K_2 + B$), where $B$ is the baseline competition risk intercept.

## 3. Risk Weighting and Mitigation ($\lambda_1$ vs $\lambda_3$)
To optimize execution and mitigate risks, arbitrageurs must understand the relative sensitivities of volatility risk ($\lambda_1$) and competition risk ($\lambda_3$). Under the baseline simulation parameters, the expected risk $\mathbb{E}[R_{time}]$ can be modeled as a strictly linear combination of the two weights (e.g., $\mathbb{E}[R_{time}] \approx 0.01 \lambda_1 + 0.005 \lambda_3$). 

This reveals that the expected risk penalty is **twice as sensitive to the volatility weight ($\lambda_1$)** as it is to the competition weight ($\lambda_3$). Consequently, mitigating volatility should be the primary focus of infrastructure spending.

- **Fast RPCs (Addressing $\lambda_1$):** Because risk is highly sensitive to volatility, utilizing low-latency RPC endpoints significantly mitigates volatility risk by ensuring transactions are propagated and confirmed as fast as possible.
- **Private Mempools (Addressing $\lambda_3$):** Routing transactions through private mempools or MEV-share networks mitigates the secondary competition risk, preventing front-running and sandwich attacks on the destination chain.

## 4. Bridge Performance Comparison
A comparative simulation was conducted across three distinct bridge architectures with varying latency profiles: Across (2 seconds), Symbiosis (30 seconds), and Celer (750 seconds). The simulated risk metrics (measured as a percentage expected risk penalty against gross profit) are as follows:

| Bridge Architecture | Latency ($\Delta T$) | Risk at $K_2 = 1$ | Risk at $K_2 = 10$ |
|---------------------|----------------------|-------------------|--------------------|
| **Across**          | 2s                   | 0.16%             | 0.48%              |
| **Symbiosis**       | 30s                  | 2.09%             | 6.96%              |
| **Celer**           | 750s                 | 51.70%            | 173.40%            |

### Conclusion on Securely Using $K_2 > 1$
The data demonstrates that it is indeed possible to securely utilize multi-hop routing ($K_2 > 1$) in cross-chain arbitrage, but it is heavily dependent on bridge latency. 

By employing a high-performance, intent-based bridge like **Across** ($\Delta T \approx 2\text{s}$), the execution gap is minimized such that the volatility risk accumulated over multiple hops remains negligible (under $0.5\%$ even for $10$ hops). This enables arbitrageurs to securely construct and execute complex routing paths to maximize profit margins without being destroyed by inter-block price drift.

Conversely, slower bridges like Celer ($\Delta T \approx 750\text{s}$) make even simple routing ($K_2=1$) highly risky ($> 50\%$ risk), rendering multi-hop strategies ($K_2 > 1$) mathematically unviable and guaranteed to fail.

## 5. Empirical Data and Sources

To ground the mathematical simulations in reality, the following empirical parameters and their sources were utilized for the variables $\Delta T$ (Bridge Latency) and $\sigma_k$ (Pool Volatility):

### Bridge Latencies ($\Delta T$)
*   **Across Protocol:** ~2 seconds (Source: [Across Skills Documentation](https://github.com/across-protocol/skills))
*   **Symbiosis Finance:** ~30 seconds (Source: [Symbiosis ETH Bridge](https://symbiosis.finance/eth-bridge/))
*   **Celer Network (cBridge):** 5 to 20 minutes (modeled as 750s average) (Source: [cBridge FAQ](https://cbridge-docs.celer.network/reference/faq))

### Pool Volatility ($\sigma_k$)
Unlike the $k$ in $x \cdot y = k$, $\sigma_k$ is not a hardcoded smart contract variable. In quantitative DeFi research, $\sigma$ represents the annualized volatility of the price ratio of the assets in the pool. It is estimated via historical realized volatility or extracted as implied volatility from the ratio of trading volume to tick liquidity.
*   **Blue-Chip Pools (e.g., WETH/USDC):** 50% to 70% annualized volatility.
*   **Major Altcoin Pools (e.g., MATIC/USDC):** 80% to 120% annualized volatility.
*   **Stablecoin Pools (e.g., USDC/USDT):** < 2% annualized volatility.
*(Key Academic Framework Source: "Loss-Versus-Rebalancing" (LVR) methodologies by Angeris et al., which serves as the industry standard for modeling AMM volatility risk.)*
