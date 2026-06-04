import numpy as np
import matplotlib.pyplot as plt
from typing import Tuple

def run_pe_sensitivity_analysis(
    g_expected: float = 0.06,
    pe_min: float = 0.00,
    pe_max: float = 0.05,
    steps: int = 1000
) -> Tuple[np.ndarray, np.ndarray, float]:
    """
    Run sensitivity analysis for the execution failure probability (p_e),
    isolating the failure risk overhead R_fail.
    
    Parameters:
    -----------
    g_expected : float
        Expected gross profit margin of the arbitrage trade.
    pe_min : float
        Minimum value of p_e to evaluate.
    pe_max : float
        Maximum value of p_e to evaluate.
    steps : int
        Number of steps in the p_e parameter space.
        
    Returns:
    --------
    Tuple[np.ndarray, np.ndarray, float]:
        - pe_vals: Array of failure probabilities.
        - r_fail_vals: Array of corresponding cross-chain failure risk overheads.
        - threshold: The exact failure probability threshold where arbitrage profit becomes zero.
    """
    # Create the linearly spaced array for p_e (from 0% to 5%)
    pe_vals = np.linspace(pe_min, pe_max, steps)
    
    # Calculate R_fail for each p_e
    # R_fail = 2 * p_e
    # The factor of 2 accounts for:
    # 1. Loss of expected arbitrage gain (opportunity cost)
    # 2. Direct capital losses/transaction costs on the failed leg
    r_fail_vals = 2.0 * pe_vals
    
    # Calculate the exact theoretical threshold where R_fail = G_expected
    # G_expected = 2 * p_e  =>  p_e = G_expected / 2
    threshold = g_expected / 2.0
    
    return pe_vals, r_fail_vals, threshold

def plot_sensitivity(
    pe_vals: np.ndarray,
    r_fail_vals: np.ndarray,
    g_expected: float,
    threshold: float,
    output_path: str = "pe_sensitivity_analysis.png"
):
    """
    Generate and save a premium visualization of the isolated failure risk sensitivity.
    
    Parameters:
    -----------
    pe_vals : np.ndarray
        Array of failure probabilities.
    r_fail_vals : np.ndarray
        Array of failure risk overheads.
    g_expected : float
        Expected gross profit margin.
    threshold : float
        Wipeout failure probability threshold.
    output_path : str
        File path to save the chart.
    """
    plt.figure(figsize=(10, 6))
    plt.style.use('seaborn-v0_8-whitegrid')
    
    # Plot the R_fail curve
    plt.plot(pe_vals, r_fail_vals, color='#0d3b66', lw=3, label=r'Cross-Chain Failure Risk ($R_{fail} = 2 \cdot p_e$)')
    
    # Plot the Gross Expected Revenue constraint
    plt.axhline(g_expected, color='#d62728', linestyle='--', lw=2.5, 
                label=rf'Gross Revenue Constraint ($G_{{expected}}$ = {g_expected*100:.1f}%)')
    
    # Plot the vertical line indicating the wipeout threshold
    plt.axvline(threshold, color='#f4a261', linestyle=':', lw=2,
                label=rf'Isolated Wipeout Threshold ($p_e^*$ = {threshold*100:.3f}%)')
    
    # Shading the Profitable Zone (R_fail < G_expected)
    plt.fill_between(
        pe_vals, 0, r_fail_vals,
        where=(r_fail_vals <= g_expected),
        color='#2a9d8f', alpha=0.3, interpolate=True,
        label=r'Profitable Zone ($R_{fail} < G_{expected}$)'
    )
    
    # Shading the Unprofitable Zone (R_fail > G_expected)
    plt.fill_between(
        pe_vals, 0, r_fail_vals,
        where=(r_fail_vals > g_expected),
        color='#e76f51', alpha=0.3, interpolate=True,
        label=r'Unprofitable Zone ($R_{fail} > G_{expected}$)'
    )
    
    # Formatting
    plt.title('Sensitivity Analysis of Isolated Leg-2 Failure Risk ($R_{fail}$)', fontsize=14, fontweight='bold', pad=15)
    plt.xlabel('Leg-2 Failure Probability ($p_e$)', fontsize=12)
    plt.ylabel('Dimensionless Failure Risk ($R_{fail}$)', fontsize=12)
    
    # Annotate the wipeout point
    plt.plot(threshold, g_expected, 'o', color='#e76f51', markersize=8)
    plt.annotate(
        rf'Wipeout Point\n$p_e$ = {threshold*100:.2f}%',
        xy=(threshold, g_expected),
        xytext=(threshold + 0.003, g_expected - 0.008),
        arrowprops=dict(facecolor='black', shrink=0.08, width=1, headwidth=6),
        fontsize=10,
        fontweight='bold',
        bbox=dict(boxstyle="round,pad=0.3", fc="white", edgecolor="gray", alpha=0.9)
    )
    
    # Set axis limits
    plt.xlim(pe_vals.min(), pe_vals.max())
    plt.ylim(0, r_fail_vals.max() * 1.1)
    
    # Format axes to percentages for readability
    plt.gca().xaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: '{:.1%}'.format(y)))
    plt.gca().yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: '{:.1%}'.format(y)))
    
    plt.legend(loc='lower right', frameon=True, facecolor='white', framealpha=0.9, fontsize=10)
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

if __name__ == "__main__":
    # Baseline Parameters
    G_EXPECTED = 0.06      # Expected gross profit margin (6%)
    PE_MIN = 0.00          # 0%
    PE_MAX = 0.05          # 5%
    STEPS = 1000
    
    print("=" * 65)
    print("      CROSS-CHAIN REORG / GAS FAILURE STANDALONE SENSITIVITY   ")
    print("===============================================================")
    print(f"Inputs:")
    print(f"  - Expected Gross Revenue (G_expected): {G_EXPECTED*100:.2f}%")
    print(f"  - Evaluation range for p_e:            {PE_MIN*100:.1f}% to {PE_MAX*100:.1f}%")
    print("-" * 65)
    
    # Run calculations
    pe_vals, r_fail_vals, threshold = run_pe_sensitivity_analysis(
        g_expected=G_EXPECTED,
        pe_min=PE_MIN,
        pe_max=PE_MAX,
        steps=STEPS
    )
    
    # Print Wipeout Threshold to console
    print("Sensitivity Analysis Results (Isolated Failure Risk):")
    print(f"  1. Theoretical Wipeout Threshold (p_e*): {threshold * 100:.3f}%")
    
    # Determine the status of typical parameter states
    print("-" * 65)
    print("Viability at Standard Network Thresholds:")
    for test_pe in [0.005, 0.010, 0.0175, 0.020, 0.030]:
        total_risk = 2 * test_pe
        profitable = total_risk < G_EXPECTED
        status = "PROFITABLE" if profitable else "UNPROFITABLE (Wiped out)"
        print(f"  - Failure probability (p_e) = {test_pe*100:5.2f}%: Failure Risk = {total_risk*100:5.2f}% | Status: {status}")
        
    # Generate visualization
    output_image = "pe_sensitivity_analysis.png"
    plot_sensitivity(pe_vals, r_fail_vals, G_EXPECTED, threshold, output_path=output_image)
    
    print("-" * 65)
    print(f"Sensitivity plot saved to: {output_image}")
    print("=" * 65)
