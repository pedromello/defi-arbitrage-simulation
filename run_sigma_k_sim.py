import numpy as np
import matplotlib.pyplot as plt
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator

sigma_k_values = np.linspace(0.001, 0.05, 50)
expected_r_times = []

for sigma_k in sigma_k_values:
    sim = CrossChainArbitrageSimulator(
        mean_t_bnb=3.0,
        mean_delta_t_poly=2.0,
        sigma_k_sum=sigma_k,
        tau=0.001,
        lambda_1=1.0,
        lambda_3=1.0,
        num_iterations=10000,
        seed=42
    )
    results = sim.run()
    expected_r_times.append(np.mean(results["R_time"]))

plt.figure(figsize=(10, 6))
plt.style.use('seaborn-v0_8-whitegrid')
plt.plot(sigma_k_values, expected_r_times, color='#1f77b4', lw=2, marker='o', markersize=4)
plt.title('Expected Risk Penalty vs. Pool Volatility')
plt.xlabel('Combined Volatility (sigma_k_sum)')
plt.ylabel('Expected Time-dependent Risk (E[R_time])')
plt.grid(True)
plt.tight_layout()
plt.savefig('sigma_k_variance.png', dpi=300)
plt.close()
