import numpy as np
import matplotlib.pyplot as plt
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator

def run_real_world_k2_sim():
    # Real-world parameters based on web research
    mean_t_bnb = 0.45        # BNB Chain block time (0.45 seconds)
    mean_delta_t_poly = 300.0 # Bridge time (5 mins) + Polygon execution
    sigma_base = 0.000177    # Per-second volatility for MATIC/USDC (100% annualized)
    tau = 0.0005             # Assumed competition risk per second
    lambda_1 = 1.0           
    lambda_3 = 1.0           
    
    # K2 values representing realistic multi-hop routing paths (1 to 10 swaps)
    k2_values = np.arange(1, 11)
    expected_risks = []
    
    np.random.seed(42)
    
    for k2 in k2_values:
        # Linear relationship as concluded in the previous step
        sigma_k_sum = k2 * sigma_base
        
        sim = CrossChainArbitrageSimulator(
            mean_t_bnb=mean_t_bnb,
            mean_delta_t_poly=mean_delta_t_poly,
            sigma_k_sum=sigma_k_sum,
            tau=tau,
            lambda_1=lambda_1,
            lambda_3=lambda_3,
            num_iterations=10000,
            seed=42
        )
        
        results = sim.run()
        expected_risks.append(np.mean(results["R_time"]))
        
    plt.figure(figsize=(10, 6))
    plt.style.use('seaborn-v0_8-whitegrid')
    
    plt.plot(k2_values, expected_risks, marker='o', color='#2a9d8f', lw=3, markersize=8)
    
    plt.title('Real-World Cross-Chain Arbitrage Risk (BNB to Polygon)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Number of Swaps on Destination Chain ($K_2$)', fontsize=12)
    plt.ylabel('Expected Risk Penalty $E[R_{time}]$', fontsize=12)
    plt.xticks(k2_values)
    plt.grid(True, linestyle='--', alpha=0.7)
    
    # Annotate key points
    plt.annotate(
        f'1 Swap (Direct Route)\nRisk: {expected_risks[0]:.4f}',
        xy=(1, expected_risks[0]),
        xytext=(1.5, expected_risks[0] + 0.05),
        arrowprops=dict(facecolor='black', shrink=0.08, width=1, headwidth=6),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", edgecolor="gray", alpha=0.9)
    )
    
    plt.annotate(
        f'10 Swaps (Complex Route)\nRisk: {expected_risks[-1]:.4f}',
        xy=(10, expected_risks[-1]),
        xytext=(7, expected_risks[-1] - 0.05),
        arrowprops=dict(facecolor='black', shrink=0.08, width=1, headwidth=6),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", edgecolor="gray", alpha=0.9)
    )
    
    output_path = "real_world_k2_variance.png"
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()
    
    print(f"Chart saved as {output_path}")
    print(f"Base Risk (K2=1): {expected_risks[0]:.6f}")
    print(f"Max Risk (K2=10): {expected_risks[-1]:.6f}")

if __name__ == "__main__":
    run_real_world_k2_sim()
