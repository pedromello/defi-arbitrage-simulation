import numpy as np
import scipy.stats as stats
import matplotlib.pyplot as plt
from typing import Dict, Union, Tuple

class CrossChainArbitrageSimulator:
    """
    A simulator to model and analyze the Cross-Chain Risk Overhead (R_CC) 
    in decentralized exchanges, based on the empirical study by Mazor and Rottenstreich.
    
    This simulator models block arrival times using Exponential distributions
    and computes the risk penalty applied to gross arbitrage revenue.
    """
    
    def __init__(self, 
                 mean_t_bnb: float = 3.0, 
                 mean_delta_t_poly: float = 2.0,
                 sigma_k_sum: Union[float, np.ndarray] = 0.005,
                 tau: Union[float, np.ndarray] = 0.001,
                 p_e: Union[float, np.ndarray] = 0.02,
                 lambda_1: float = 1.0,
                 lambda_3: float = 1.0,
                 num_iterations: int = 10000,
                 seed: int = 42):
        """
        Initialize the simulator parameters.
        
        Parameters:
        -----------
        mean_t_bnb : float
            Expected time (seconds) to execute the first transaction on BNB Chain.
        mean_delta_t_poly : float
            Expected execution gap (seconds) on Polygon before the second leg completes.
        sigma_k_sum : float or np.ndarray
            Combined volatility of target liquidity pools on the second chain.
            Can be a scalar or an array of length num_iterations.
        tau : float or np.ndarray
            Competition/front-running risk factor per unit of time.
            Can be a scalar or an array of length num_iterations.
        p_e : float or np.ndarray
            Probability of execution failure on the second leg (e.g., chain reorg or gas spike).
            Can be a scalar or an array of length num_iterations.
        lambda_1 : float
            Sensitivity weight for volatility risk.
        lambda_3 : float
            Sensitivity weight for competition/front-running risk.
        num_iterations : int
            Number of paths to simulate.
        seed : int
            Random seed for reproducibility.
        """
        self.mean_t_bnb = mean_t_bnb
        self.mean_delta_t_poly = mean_delta_t_poly
        self.sigma_k_sum = sigma_k_sum
        self.tau = tau
        self.p_e = p_e
        self.lambda_1 = lambda_1
        self.lambda_3 = lambda_3
        self.num_iterations = num_iterations
        self.seed = seed
        
    def run(self) -> Dict[str, np.ndarray]:
        """
        Run the Monte Carlo simulation.
        
        Returns:
        --------
        dict: A dictionary containing arrays for:
            - 'T': Execution times on the first chain.
            - 'delta_T': Execution gaps on the second chain.
            - 'T2': Total execution times.
            - 'R_cc': Computed cross-chain risk overhead values.
        """
        # Set the random seed to ensure consistent results across runs
        np.random.seed(self.seed)
        
        # --- BLOCK ARRIVALS MODELING ---
        # Blockchain block arrival times represent the time elapsed until a new block is mined.
        # This is traditionally modeled as a Poisson process where block arrivals are independent 
        # events occurring at a constant average rate.
        # Consequently, the time between consecutive blocks (inter-arrival time) follows an 
        # Exponential distribution. 
        #
        # Probability Density Function (PDF) of Exponential distribution:
        # f(x; beta) = (1/beta) * e^(-x/beta) for x >= 0, where beta is the mean inter-arrival time (scale).
        #
        # We generate random samples using np.random.exponential where the 'scale' parameter is 
        # the mean duration of the respective chain's block confirmation time.
        
        # Generate T: time to execute the first transaction (BNB Chain, mean = 3s)
        T = np.random.exponential(scale=self.mean_t_bnb, size=self.num_iterations)
        
        # Generate delta_T (T2 - T): execution gap on the second chain (Polygon, mean = 2s)
        delta_T = np.random.exponential(scale=self.mean_delta_t_poly, size=self.num_iterations)
        
        # Calculate T2: total time to execute both transactions (T2 = T + delta_T)
        T2 = T + delta_T
        
        # --- RISK OVERHEAD CALCULATION ---
        # R_cc = lambda_1 * (T2 - T) * sum(sigma_k) + lambda_3 * T2 * tau + 2 * p_e
        # Note: If sigma_k_sum, tau, or p_e are passed as arrays of size (num_iterations),
        # NumPy's element-wise operation handles them automatically.
        
        volatility_risk = self.lambda_1 * delta_T * self.sigma_k_sum
        competition_risk = self.lambda_3 * T2 * self.tau
        execution_failure_risk = 2.0 * self.p_e
        
        R_cc = volatility_risk + competition_risk + execution_failure_risk
        
        return {
            "T": T,
            "delta_T": delta_T,
            "T2": T2,
            "R_cc": R_cc
        }

def analyze_and_plot(r_cc: np.ndarray, output_path: str = "r_cc_distribution.png") -> Tuple[float, float]:
    """
    Calculate statistical metrics (Expected Value, 95% VaR) and save a high-quality visualization.
    
    Parameters:
    -----------
    r_cc : np.ndarray
        Array of simulated R_cc values.
    output_path : str
        Path where the distribution plot will be saved.
        
    Returns:
    --------
    tuple: (mean_R_cc, var_95_R_cc)
    """
    # 1. Expected Risk Penalty: E[R_cc]
    mean_r_cc = np.mean(r_cc)
    
    # 2. 95% Value at Risk (VaR): 95th percentile of the risk distribution
    # This represents the threshold where, with 95% confidence, the risk overhead
    # will not exceed this value (i.e., the worst 5% of execution gap scenarios).
    var_95 = np.percentile(r_cc, 95)
    
    # 3. Visualization Setup
    plt.figure(figsize=(10, 6))
    
    # Plot formatting (Premium / Modern theme)
    plt.style.use('seaborn-v0_8-whitegrid')
    
    # Generate histogram
    # density=True standardizes the y-axis to represent probability density rather than counts
    n, bins, patches = plt.hist(r_cc, bins=60, density=True, alpha=0.4, color='#1f77b4', edgecolor='none', label='Simulated $R_{CC}$')
    
    # Compute and plot Kernel Density Estimate (KDE) curve using SciPy for a smooth fit
    kde = stats.gaussian_kde(r_cc)
    x_range = np.linspace(r_cc.min(), r_cc.max(), 1000)
    plt.plot(x_range, kde(x_range), color='#0d3b66', lw=2, label='Kernel Density Estimate (KDE)')
    
    # Draw vertical lines for Mean and 95% VaR
    plt.axvline(mean_r_cc, color='#e76f51', linestyle='--', linewidth=2, 
                label=f'Expected Risk $E[R_{{CC}}]$: {mean_r_cc:.5f}')
    plt.axvline(var_95, color='#d62728', linestyle='-.', linewidth=2, 
                label=f'95% VaR Threshold: {var_95:.5f}')
    
    # Fill the tail risk area (above 95% VaR) to emphasize worst-case scenarios
    x_tail = np.linspace(var_95, r_cc.max(), 200)
    plt.fill_between(x_tail, 0, kde(x_tail), color='#d62728', alpha=0.2, label='Tail Risk (Worst 5%)')
    
    # Annotations and Labels
    plt.title('Monte Carlo Simulation of Cross-Chain Risk Overhead ($R_{CC}$)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Cross-Chain Risk Overhead ($R_{CC}$)', fontsize=12)
    plt.ylabel('Probability Density', fontsize=12)
    
    # Legend formatting
    plt.legend(loc='upper right', frameon=True, facecolor='white', framealpha=0.9, fontsize=10)
    
    # Adjust layout and save plot
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()
    
    return mean_r_cc, var_95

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
    print("      CROSS-CHAIN ARBITRAGE RISK OVERHEAD SIMULATOR          ")
    print("    (Model: Mazor & Rottenstreich Empirical Study)          ")
    print("=" * 65)
    print(f"Running simulation with {NUM_ITERATIONS:,} iterations...")
    print(f"  - Mean T (BNB Chain):      {MEAN_T_BNB}s")
    print(f"  - Mean Delta T (Polygon):  {MEAN_DELTA_T_POLY}s")
    print(f"  - Combined Volatility:     {SIGMA_K_SUM}")
    print(f"  - Competition Risk (tau):  {TAU}/s")
    print(f"  - Fail Probability (p_e):   {P_E * 100}%")
    print(f"  - Weights (lambda_1, 3):   {LAMBDA_1}, {LAMBDA_3}")
    print("-" * 65)
    
    # Initialize and run simulator
    simulator = CrossChainArbitrageSimulator(
        mean_t_bnb=MEAN_T_BNB,
        mean_delta_t_poly=MEAN_DELTA_T_POLY,
        sigma_k_sum=SIGMA_K_SUM,
        tau=TAU,
        p_e=P_E,
        lambda_1=LAMBDA_1,
        lambda_3=LAMBDA_3,
        num_iterations=NUM_ITERATIONS
    )
    
    results = simulator.run()
    
    # Analyze and plot results
    output_image = "r_cc_distribution.png"
    mean_val, var_95 = analyze_and_plot(results["R_cc"], output_path=output_image)
    
    # Calculate execution gap statistics for additional quantitative context
    mean_gap = np.mean(results["delta_T"])
    max_gap = np.max(results["delta_T"])
    
    # Print results to console
    print(f"Simulation completed successfully!")
    print(f"  1. Expected Risk Penalty E[R_CC]:   {mean_val:.6f}")
    print(f"  2. 95% Value at Risk (VaR):        {var_95:.6f}")
    print("-" * 65)
    print("Additional Quantitative Insights:")
    print(f"  - Simulated Mean Execution Gap:     {mean_gap:.4f} seconds")
    print(f"  - Simulated Max Execution Gap:      {max_gap:.4f} seconds")
    print(f"  - Volatility-induced Risk (Mean):   {np.mean(LAMBDA_1 * results['delta_T'] * SIGMA_K_SUM):.6f}")
    print(f"  - Competition-induced Risk (Mean):  {np.mean(LAMBDA_3 * results['T2'] * TAU):.6f}")
    print(f"  - Static Leg-2 Failure Penalty:     {2.0 * P_E:.6f}")
    print(f"  - Plot saved to:                    {output_image}")
    print("=" * 65)
