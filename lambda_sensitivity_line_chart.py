import numpy as np
import matplotlib.pyplot as plt
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator
import os

def generate_lambda_line_chart():
    lambda_vals = np.linspace(0, 5, 21)
    
    risk_lambda1_varying = []
    risk_lambda3_varying = []
    
    # Baseline for the constant parameter
    baseline_val = 1.0
    
    print("Simulating lambda1 sensitivity...")
    for l1 in lambda_vals:
        sim = CrossChainArbitrageSimulator(lambda_1=l1, lambda_3=baseline_val, num_iterations=5000, seed=42)
        results = sim.run()
        risk_lambda1_varying.append(np.mean(results['R_time']))
        
    print("Simulating lambda3 sensitivity...")
    for l3 in lambda_vals:
        sim = CrossChainArbitrageSimulator(lambda_1=baseline_val, lambda_3=l3, num_iterations=5000, seed=42)
        results = sim.run()
        risk_lambda3_varying.append(np.mean(results['R_time']))
        
    plt.figure(figsize=(10, 6))
    plt.style.use('seaborn-v0_8-whitegrid')
    
    plt.plot(lambda_vals, risk_lambda1_varying, marker='o', label=r'Varying $\lambda_1$ (with $\lambda_3=1.0$)', color='#d62828', lw=3)
    plt.plot(lambda_vals, risk_lambda3_varying, marker='s', label=r'Varying $\lambda_3$ (with $\lambda_1=1.0$)', color='#003049', lw=3)
    
    plt.title('Risk Sensitivity: Volatility ($\lambda_1$) vs Competition ($\lambda_3$)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Lambda Value (Weight)', fontsize=12)
    plt.ylabel('Expected Risk Penalty $\mathbb{E}[R_{time}]$', fontsize=12)
    plt.legend(fontsize=11)
    plt.grid(True, linestyle='--', alpha=0.7)
    
    plt.tight_layout()
    output_path = os.path.join(os.path.dirname(__file__), 'lambda_sensitivity.png')
    plt.savefig(output_path, dpi=300)
    print(f"Chart saved to {output_path}")

if __name__ == '__main__':
    generate_lambda_line_chart()
