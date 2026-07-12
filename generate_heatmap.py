import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator
import os

def generate_heatmap():
    lambda1_vals = np.linspace(0, 5, 51)
    lambda3_vals = np.linspace(0, 5, 51)
    
    expected_R_time = np.zeros((len(lambda3_vals), len(lambda1_vals)))
    
    for i, l3 in enumerate(lambda3_vals):
        for j, l1 in enumerate(lambda1_vals):
            sim = CrossChainArbitrageSimulator(lambda_1=l1, lambda_3=l3, num_iterations=5000)
            results = sim.run()
            expected_R_time[i, j] = np.mean(results['R_time'])
            
    plt.figure(figsize=(10, 8))
    # Note: imshow places (0,0) at top-left, we want lambda3 (y-axis) from 0 to 5 going up, 
    # so we should use origin='lower' in heatmap or just use seaborn and invert y-axis.
    ax = sns.heatmap(expected_R_time, xticklabels=np.round(lambda1_vals, 1), yticklabels=np.round(lambda3_vals, 1), cmap='viridis')
    ax.invert_yaxis()
    
    # Reduce ticks to avoid clutter
    ax.set_xticks(np.arange(0, len(lambda1_vals), 10))
    ax.set_xticklabels(np.round(lambda1_vals[::10], 1))
    ax.set_yticks(np.arange(0, len(lambda3_vals), 10))
    ax.set_yticklabels(np.round(lambda3_vals[::10], 1))
    
    plt.xlabel('Lambda 1 (Volatility Risk Weight)')
    plt.ylabel('Lambda 3 (Competition Risk Weight)')
    plt.title('Expected R_time Heatmap (Lambda 1 vs Lambda 3)')
    
    plt.tight_layout()
    output_path = os.path.join(os.path.dirname(__file__), 'heatmap_lambda.png')
    plt.savefig(output_path, dpi=300)
    print(f"Heatmap saved to {output_path}")

if __name__ == '__main__':
    generate_heatmap()
