import numpy as np
import matplotlib.pyplot as plt
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator

def run_bridge_comparison():
    mean_t_bnb = 0.45        
    sigma_base = 0.000177    
    tau = 0.0005             
    lambda_1 = 1.0           
    lambda_3 = 1.0           
    
    # Bridge scenarios
    bridges = {
        'Across (2s)': 2.0,
        'Symbiosis (30s)': 30.0,
        'Celer (12.5m / 750s)': 750.0
    }
    
    k2_values = np.arange(1, 11)
    
    plt.figure(figsize=(12, 7))
    plt.style.use('seaborn-v0_8-whitegrid')
    
    colors = {'Across (2s)': '#2a9d8f', 'Symbiosis (30s)': '#e9c46a', 'Celer (12.5m / 750s)': '#e76f51'}
    
    results_dict = {name: [] for name in bridges.keys()}
    
    for name, bridge_time in bridges.items():
        expected_risks = []
        for k2 in k2_values:
            sigma_k_sum = k2 * sigma_base
            sim = CrossChainArbitrageSimulator(
                mean_t_bnb=mean_t_bnb,
                mean_delta_t_poly=bridge_time,
                sigma_k_sum=sigma_k_sum,
                tau=tau,
                lambda_1=lambda_1,
                lambda_3=lambda_3,
                num_iterations=10000,
                seed=42
            )
            res = sim.run()
            expected_risks.append(np.mean(res["R_time"]))
            
        plt.plot(k2_values, expected_risks, marker='o', label=name, color=colors[name], lw=3, markersize=8)
        results_dict[name] = expected_risks

    plt.title('Bridge Protocol Performance vs. Routing Complexity (BNB to Polygon)', fontsize=15, fontweight='bold', pad=15)
    plt.xlabel('Number of Swaps on Destination Chain ($K_2$)', fontsize=13)
    plt.ylabel('Expected Risk Penalty $E[R_{time}]$', fontsize=13)
    plt.xticks(k2_values)
    plt.legend(title="Bridge Protocol", fontsize=11, title_fontsize=12)
    plt.grid(True, linestyle='--', alpha=0.7)
    
    output_path = "bridge_comparison_sim.png"
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()
    
    print(f"Chart saved as {output_path}")
    for name in bridges.keys():
        print(f"--- {name} ---")
        print(f"Risk at K2=1: {results_dict[name][0]:.4f}")
        print(f"Risk at K2=5: {results_dict[name][4]:.4f}")
        print(f"Risk at K2=10: {results_dict[name][-1]:.4f}")

if __name__ == "__main__":
    run_bridge_comparison()
