"""
Cooling Technology Adoption Optimization Model
===============================================

Main entry point. Run this file to execute the optimization.

Usage:
    python main.py
"""

import os
from datetime import datetime
from model import create_model
from utils import solve_model, print_results, save_results, save_summary_table, save_summary_aggregated, save_technology_demand, plot_results_from_csv, plot_individual_archetypes, plot_capacity_levels

# =============================================================================
# CONFIGURATION
# =============================================================================
RUN_OPTIMIZATION = True   # Set False to skip optimization (use existing results)
RUN_PLOT = False          # Set False to skip plotting

# Create timestamped output folder
TIMESTAMP = datetime.now().strftime('%Y-%m-%d_%H%M')
# Written to OPTIMUM_OUTPUT_DIR when set, so run.py can place the
# results where the figure scripts look for them.
OUTPUT_DIR = os.environ.get('OPTIMUM_OUTPUT_DIR') or os.path.join(
    'output', TIMESTAMP)
RESULTS_FILE = os.path.join(OUTPUT_DIR, 'adoption_results.csv')
SUMMARY_FILE = os.path.join(OUTPUT_DIR, 'adoption_summary.csv')
SUMMARY_AGG_FILE = os.path.join(OUTPUT_DIR, 'adoption_summary_aggregated.csv')
SUMMARY_AGG_FILE_2080 = os.path.join(OUTPUT_DIR, 'adoption_summary_aggregated_2080.csv')
TECH_DEMAND_FILE = os.path.join(OUTPUT_DIR, 'technology_demand.csv')
PLOT_FILE = os.path.join(OUTPUT_DIR, 'adoption_results.png')


def main():
    """Run the optimization and/or plotting."""

    # Ensure output directory exists
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    if RUN_OPTIMIZATION:
        run_optimization()

    if RUN_PLOT:
        run_plotting()


def run_optimization():
    """Run the optimization model and save results."""

    print("="*60)
    print("COOLING TECHNOLOGY ADOPTION OPTIMIZATION")
    print("="*60)

    # Configuration
    # Extended to 2100 so model sees full equipment lifetime benefits
    # This avoids bias against long-lifetime equipment in later years
    # Results filtered to 2050 for reporting
    years = [2025, 2030, 2035, 2040, 2045, 2050, 2055, 2060, 2065, 2070, 2075, 2080, 2085, 2090, 2095, 2100]

    # Create model
    print("\nCreating model...")
    model = create_model(
        years=years,
        comfort_category='II',      # EN 16798 normal expectation
        elec_price=0.25,            # EUR/kWh
        diffusion_min=0.10,         # fitted: observed Vienna ramp 2020-24 = ~10pp per 5yr
        diffusion_max=0.20,         # fitted: peak of observed-logistic increments (~18-20pp)
        diffusion_midpoint=2033,    # fitted envelope reaches max in early 2030s
        diffusion_steepness=0.35,   # fitted logistic k~0.16/yr on the increment envelope
        # Climate trend: annual increase in cooling demand due to climate change
        # Formula: climate_factor = 1 + climate_trend × (year - 2025)
        # To calculate from temperature projections:
        #   1. Get projected temp increase (e.g., +1.05°C by 2050 vs baseline)
        #   2. Multiply by ~4% per °C (cooling demand sensitivity)
        #   3. Divide by years: climate_trend = (temp_increase × 0.04) / 25
        # Examples:
        #   +1.0°C by 2050 → climate_trend = 0.0016
        #   +2.0°C by 2050 → climate_trend = 0.0032
        #   +3.0°C by 2050 → climate_trend = 0.0048
        # Current: +1.05°C by 2050 → 0.002 (results in +5% cooling demand by 2050)
        climate_trend=0.002
    )

    print(f"\nModel size:")
    print(f"  - Years: {len(years)}")
    print(f"  - Technologies: {len(model.T)}")
    print(f"  - Archetypes: {len(model.A)}")
    print(f"  - Segments: {len(model.S)}")
    print(f"  - Capacity levels: {len(model.C)}")

    # Solve
    results = solve_model(model, solver='glpk')  # Use 'gurobi' if license available

    # Report results
    print_results(model)

    # Save to CSV
    save_results(model, filename=RESULTS_FILE)

    # Save summary table (archetypes as rows, years as columns)
    save_summary_table(model, filename=SUMMARY_FILE)

    # Save aggregated summary (20 rows: one per building_category, weighted avg by stock)
    save_summary_aggregated(model, filename=SUMMARY_AGG_FILE)  # 2050
    save_summary_aggregated(model, filename=SUMMARY_AGG_FILE_2080, report_until=2080)  # 2080

    # Save technology demand (new installations per year by technology)
    save_technology_demand(model, filename=TECH_DEMAND_FILE)


def run_plotting():
    """Plot results from saved CSV file."""

    if not os.path.exists(RESULTS_FILE):
        print(f"\nError: Results file not found: {RESULTS_FILE}")
        print("Run optimization first (set RUN_OPTIMIZATION = True)")
        return

    print(f"\nPlotting results from: {RESULTS_FILE}")

    # Summary plots (individual figures)
    plot_results_from_csv(RESULTS_FILE, output_dir=OUTPUT_DIR)

    # Individual archetype plots (stacked by technology)
    # Also generates: tech_by_segment.png, diffusion_comparison.png
    plot_individual_archetypes(RESULTS_FILE, output_dir=OUTPUT_DIR)

    # Capacity level analysis
    plot_capacity_levels(RESULTS_FILE, output_dir=OUTPUT_DIR)


if __name__ == "__main__":
    main()
