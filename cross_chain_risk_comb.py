import numpy as np
import scipy.stats as stats
import matplotlib.pyplot as plt
from typing import Dict, Tuple
from cross_chain_arbitrage_sim import CrossChainArbitrageSimulator

def run_combined_analysis(
    mean_t_bnb: float = 3.0,
    mean_delta_t_poly: float = 2.0,
    sigma_k_sum: float = 0.005,
    tau: float = 0.001,
    p_e: float = 0.02,
    lambda_1: float = 1.0,
    lambda_3: float = 1.0,
    num_iterations: int = 10000,
    seed: int = 42
) -> Dict[str, np.ndarray]:
    """
    Combine the simulated time-dependent risk (R_time) and the failure risk (2 * p_e)
    to calculate the total Cross-Chain Risk Overhead (R_cc).
    """
    # Initialize and run the latency/time simulator
    simulator = CrossChainArbitrageSimulator(
        mean_t_bnb=mean_t_bnb,
        mean_delta_t_poly=mean_delta_t_poly,
        sigma_k_sum=sigma_k_sum,
        tau=tau,
        lambda_1=lambda_1,
        lambda_3=lambda_3,
        num_iterations=num_iterations,
        seed=seed
    )
    
    sim_results = simulator.run()
    r_time = sim_results["R_time"]
    
    # Calculate R_cc = R_time + 2 * p_e
    r_fail = 2.0 * p_e
    r_cc = r_time + r_fail
    
    return {
        "T": sim_results["T"],
        "delta_T": sim_results["delta_T"],
        "T2": sim_results["T2"],
        "R_time": r_time,
        "R_cc": r_cc
    }

def plot_combined_distribution(
    r_cc: np.ndarray,
    r_time: np.ndarray,
    r_fail: float,
    mean_r_cc: float,
    var_95: float,
    output_path: str = "r_cc_combined_distribution.png"
):
    """
    Generate and save a premium histogram showing the combined risk overhead (R_cc).
    """
    plt.figure(figsize=(10, 6))
    plt.style.use('seaborn-v0_8-whitegrid')
    
    # Plot combined R_cc histogram
    plt.hist(r_cc, bins=60, density=True, alpha=0.4, color='#2a9d8f', edgecolor='none', label=r'Combined Risk $R_{CC}$ ($R_{time} + R_{fail}$)')
    
    # Compute and plot KDE curve for combined risk
    kde = stats.gaussian_kde(r_cc)
    x_range = np.linspace(r_cc.min(), r_cc.max(), 1000)
    plt.plot(x_range, kde(x_range), color='#0d3b66', lw=2, label='KDE (Combined Risk)')
    
    # Draw vertical lines for Mean and 95% VaR of combined R_cc
    plt.axvline(mean_r_cc, color='#e76f51', linestyle='--', linewidth=2, 
                label=rf'Expected Total Risk $E[R_{{CC}}]$: {mean_r_cc:.5f}')
    plt.axvline(var_95, color='#d62728', linestyle='-.', linewidth=2, 
                label=rf'95% VaR Threshold: {var_95:.5f}')
    
    # Draw a line showing where the static failure risk penalty (R_fail) starts
    plt.axvline(r_fail, color='#e76f51', linestyle=':', linewidth=1.5,
                label=rf'Static Failure Penalty ($R_{{fail}} = 2\cdot p_e$): {r_fail:.4f}')
    
    # Fill the tail risk area
    x_tail = np.linspace(var_95, r_cc.max(), 200)
    plt.fill_between(x_tail, 0, kde(x_tail), color='#d62728', alpha=0.2, label='Tail Risk (Worst 5%)')
    
    # Formatting
    plt.title('Monte Carlo Simulation of Combined Cross-Chain Risk Overhead ($R_{CC}$)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Cross-Chain Risk Overhead ($R_{CC}$)', fontsize=12)
    plt.ylabel('Probability Density', fontsize=12)
    
    plt.legend(loc='upper right', frameon=True, facecolor='white', framealpha=0.9, fontsize=10)
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

if __name__ == "__main__":
    # Baseline Parameters
    NUM_ITERATIONS = 10000
    MEAN_T_BNB = 3.0          # Mean block/execution time for BNB Chain (seconds)
    MEAN_DELTA_T_POLY = 2.0   # Mean execution gap for Polygon (seconds)
    SIGMA_K_SUM = 0.005       # Combined target pool volatility
    TAU = 0.001               # Competition risk factor per second
    P_E = 0.02                # Execution failure probability (2%)
    LAMBDA_1 = 1.0            # Weight for volatility risk
    LAMBDA_3 = 1.0            # Weight for competition risk
    
    print("=" * 65)
    print("     COMBINED CROSS-CHAIN RISK OVERHEAD SIMULATOR          ")
    print("    (Model: Mazor & Rottenstreich Empirical Study)          ")
    print("=" * 65)
    print(f"Running simulation with {NUM_ITERATIONS:,} iterations...")
    print(f"  - Mean T (BNB Chain):      {MEAN_T_BNB}s")
    print(f"  - Mean Delta T (Polygon):  {MEAN_DELTA_T_POLY}s")
    print(f"  - Combined Volatility:     {SIGMA_K_SUM}")
    print(f"  - Competition Risk (tau):  {TAU}/s")
    print(f"  - Fail Probability (p_e):   {P_E * 100}%")
    print("-" * 65)
    
    # Run simulation and combine risks
    results = run_combined_analysis(
        mean_t_bnb=MEAN_T_BNB,
        mean_delta_t_poly=MEAN_DELTA_T_POLY,
        sigma_k_sum=SIGMA_K_SUM,
        tau=TAU,
        p_e=P_E,
        lambda_1=LAMBDA_1,
        lambda_3=LAMBDA_3,
        num_iterations=NUM_ITERATIONS
    )
    
    r_cc = results["R_cc"]
    r_time = results["R_time"]
    r_fail = 2.0 * P_E
    
    # Calculate statistics
    mean_val = np.mean(r_cc)
    var_95 = np.percentile(r_cc, 95)
    
    # Print results to console
    print(f"Simulation completed successfully!")
    print(f"  1. Expected Combined Risk E[R_CC]:  {mean_val:.6f}")
    print(f"  2. 95% Value at Risk (VaR):        {var_95:.6f}")
    print("-" * 65)
    print("Risk breakdown:")
    print(f"  - Expected Time-dependent Risk E[R_time]:   {np.mean(r_time):.6f}")
    print(f"  - Static Execution Failure Penalty R_fail:  {r_fail:.6f}")
    
    # Generate visualization
    output_image = "r_cc_combined_distribution.png"
    plot_combined_distribution(r_cc, r_time, r_fail, mean_val, var_95, output_path=output_image)
    print("-" * 65)
    print(f"Combined distribution plot saved to: {output_image}")
    print("=" * 65)
