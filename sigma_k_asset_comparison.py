import numpy as np
import matplotlib.pyplot as plt
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator
import os

def run_asset_class_comparison():
    # Asset class volatilities (per-second sigma_base)
    # 100% annualized = 0.000177 per second (from previous research)
    sigma_base_values = {
        'Stablecoin (<2% Ann.)': 0.02 * 0.000177,
        'Blue-Chip (60% Ann.)': 0.60 * 0.000177,
        'Major Altcoin (100% Ann.)': 1.00 * 0.000177
    }
    
    mean_t_bnb = 0.45
    mean_delta_t_poly = 30.0  # 30-second standard bridge time
    tau = 0.0005
    lambda_1 = 1.0
    lambda_3 = 1.0
    k2 = 2.0
    
    asset_classes = list(sigma_base_values.keys())
    expected_risks = []
    
    for asset in asset_classes:
        sigma_base = sigma_base_values[asset]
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
        expected_risks.append(np.mean(results['R_time']))
        
    # Plotting Bar Chart
    plt.figure(figsize=(9, 6))
    plt.style.use('seaborn-v0_8-whitegrid')
    
    colors = ['#2a9d8f', '#457b9d', '#e63946']
    bars = plt.bar(asset_classes, expected_risks, color=colors, width=0.5)
    
    plt.title(f'Risk Penalty by Asset Class Volatility\n(K2 = {int(k2)}, $\lambda_1=1, \lambda_3=1$, Bridge=30s)', fontsize=14, fontweight='bold', pad=15)
    plt.ylabel('Expected Risk Penalty $\mathbb{E}[R_{time}]$', fontsize=12)
    
    # Add data labels
    max_y = max(expected_risks)
    for bar in bars:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2, yval + max_y * 0.02, f'{yval:.5f}', ha='center', va='bottom', fontweight='bold')
        
    output_path = os.path.join(os.path.dirname(__file__), 'sigma_k_asset_comparison.png')
    plt.ylim(0, max_y * 1.15)  # Add some headroom for labels
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    print(f"Chart saved to {output_path}")

if __name__ == '__main__':
    run_asset_class_comparison()
