import numpy as np
import matplotlib.pyplot as plt
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator

def main():
    k2_values = np.linspace(1000, 100000, 100)
    expected_risks = []
    
    sigma_base = 0.001  # Base volatility per swap
    
    for k2 in k2_values:
        # Accumulated volatility from K2 independent discrete swaps scales with sqrt(K2)
        sigma_k_sum = k2 * sigma_base
        sim = CrossChainArbitrageSimulator(
            sigma_k_sum=sigma_k_sum,
            num_iterations=10000,
            seed=42
        )
        results = sim.run()
        mean_r_time = np.mean(results["R_time"])
        expected_risks.append(mean_r_time)
        
    plt.figure(figsize=(10, 6))
    plt.plot(k2_values, expected_risks, linewidth=2, color='darkred')
    plt.title("Expected Time-dependent Risk ($E[R_{time}]$) vs $K_2$ Size")
    plt.xlabel("$K_2$ (Number of Swaps)")
    plt.ylabel("Expected Risk $E[R_{time}]$")
    plt.grid(True, linestyle='--', alpha=0.7)
    
    output_filename = "k2_size_variance.png"
    plt.savefig(output_filename, dpi=300, bbox_inches='tight')
    print(f"Chart saved as {output_filename}")

if __name__ == "__main__":
    main()
