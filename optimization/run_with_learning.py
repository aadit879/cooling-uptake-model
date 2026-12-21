"""
Run optimization with endogenous learning curves.

Iterates:
1. Solve with current CAPEX
2. Get deployment
3. Calculate new CAPEX from learning curve
4. Repeat until converged
"""

import os
from datetime import datetime
from pyomo.environ import value

from data import TECHNOLOGIES, ARCHETYPES
from model import create_model
from utils import solve_model, print_results, save_results, save_summary_aggregated, save_cost_breakdown, save_comfort_target, save_scenario_summary
from learning_curve import BASELINE_UNITS, BASELINE_CAPEX, calculate_capex


def get_deployment_by_tech_year(model):
    """Extract cumulative units deployed by base tech and year."""
    deployment = {}

    for t in model.T:
        if t == 'no_cooling':
            continue

        base_tech = TECHNOLOGIES[t].get('base_tech', t)
        if base_tech not in BASELINE_UNITS:
            continue

        if base_tech not in deployment:
            deployment[base_tech] = {y: 0 for y in model.Y}

        for y in model.Y:
            for a in model.A:
                for s in model.S:
                    cumul = value(model.cumul_adopt[t, a, s, y])
                    stock = value(model.stock[a])
                    seg_share = value(model.seg_share[a, s])
                    units = cumul * stock * seg_share
                    deployment[base_tech][y] += units

    return deployment


def calculate_capex_trajectory(deployment, years):
    """
    Calculate CAPEX for each tech and year based on deployment.

    Year 1 = baseline CAPEX (no learning yet)
    Year N = based on cumulative deployment up to year N-1
    """
    capex = {}

    for tech in BASELINE_UNITS:
        capex[tech] = {}
        baseline_units = BASELINE_UNITS[tech]

        for i, y in enumerate(years):
            if i == 0:
                # First year: baseline
                capex[tech][y] = BASELINE_CAPEX[tech]
            else:
                # Based on prior year's cumulative
                prev_year = years[i - 1]
                new_units = deployment.get(tech, {}).get(prev_year, 0)
                total_cumulative = baseline_units + new_units
                capex[tech][y] = calculate_capex(tech, total_cumulative)

    return capex


def check_convergence(old_deploy, new_deploy, tolerance=0.01):
    """Check if deployment changed less than tolerance."""
    if old_deploy is None:
        return False

    max_change = 0
    for tech in new_deploy:
        for year in new_deploy[tech]:
            old = old_deploy.get(tech, {}).get(year, 0)
            new = new_deploy[tech][year]
            if old > 100:
                change = abs(new - old) / old
                max_change = max(max_change, change)

    print(f"  Max change: {max_change:.2%}")
    return max_change < tolerance


def run_with_learning(years=None, max_iterations=10, tolerance=0.01):
    """Run optimization with endogenous learning."""

    if years is None:
        years = list(range(2025, 2085, 5))

    timestamp = datetime.now().strftime('%Y-%m-%d_%H%M')
    # Batch mode: if RUN_GROUP is set, results go to output/<RUN_GROUP>/<scenario label>/
    # (label = climate model + passive scenario + non-default renovation rate).
    # Without RUN_GROUP: single timestamped folder, as before.
    # Market-ramp overrides (comfort-floor policy experiments; defaults = fitted values).
    # DIFFUSION_SCALE multiplies the fitted min/max delivery rates (accelerated market
    # ramp-up); DIFFUSION_MIDPOINT moves market maturity earlier; DIFFUSION_UNLIMITED=1
    # removes the cap entirely - an analytic BOUND (infinite delivery), not a scenario.
    DIFF_SCALE = float(os.environ.get('DIFFUSION_SCALE', '1.0'))
    DIFF_MIDPOINT = int(os.environ.get('DIFFUSION_MIDPOINT', '2033'))
    if os.environ.get('DIFFUSION_UNLIMITED') == '1':
        DIFF_MIN = DIFF_MAX = 1.0
    else:
        DIFF_MIN, DIFF_MAX = 0.10 * DIFF_SCALE, 0.20 * DIFF_SCALE

    # Where the results go. run.py points this at results/optimum.
    _OUT_ROOT = os.environ.get('OPTIMUM_OUTPUT_ROOT', 'output')
    run_group = os.environ.get('RUN_GROUP')
    if run_group:
        label = f"{os.environ.get('CLIMATE_MODEL', 'ICHEC_RCP85')}_{os.environ.get('PASSIVE_SCENARIO', 'none')}"
        # Suffix order must match run_production.label(): renovation, floor, market ramp
        ren = os.environ.get('RENOVATION_RATE')
        if ren and abs(float(ren) - 0.015) > 1e-9:
            label += f"_ren{ren.replace('0.', '')}"
        floor = os.environ.get('COMFORT_FLOOR')
        if floor:
            label += f'_floor{int(float(floor))}'
        if os.environ.get('DIFFUSION_UNLIMITED') == '1':
            label += '_capfree'
        elif DIFF_SCALE != 1.0:
            label += f'_ramp{DIFF_SCALE}'
        if DIFF_MIDPOINT != 2033:
            label += f'_mid{DIFF_MIDPOINT}'
        output_dir = os.path.join(_OUT_ROOT, run_group, label)
    elif _OUT_ROOT != 'output':
        # run.py sets the root, so the scenario label is the whole path
        label = (f"{os.environ.get('CLIMATE_MODEL', 'ICHEC_RCP85')}"
                 f"_{os.environ.get('PASSIVE_SCENARIO', 'none')}")
        output_dir = os.path.join(_OUT_ROOT, label)
    else:
        output_dir = os.path.join('output', f'{timestamp}_learning')
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("OPTIMIZATION WITH ENDOGENOUS LEARNING")
    print("=" * 60)
    print(f"Years: {years[0]} - {years[-1]}")
    print(f"Max iterations: {max_iterations}")
    print(f"Tolerance: {tolerance:.1%}")
    print()

    print("Baseline units:")
    for tech, units in BASELINE_UNITS.items():
        print(f"  {tech}: {units:,.0f}")

    print("\nBaseline CAPEX:")
    for tech, cost in BASELINE_CAPEX.items():
        print(f"  {tech}: €{cost:,}")

    # Start with no CAPEX trajectory (use baseline)
    capex_by_year = None
    old_deployment = None

    for iteration in range(1, max_iterations + 1):
        print(f"\n{'=' * 60}")
        print(f"ITERATION {iteration}")
        print('=' * 60)

        # Create and solve model
        model = create_model(
            years=years,
            comfort_category='II',
            elec_price=0.25,
            diffusion_min=DIFF_MIN,
            diffusion_max=DIFF_MAX,
            diffusion_midpoint=DIFF_MIDPOINT,
            diffusion_steepness=0.35,
            climate_trend=0.0,
            capex_by_year=capex_by_year
        )

        solve_model(model, solver='glpk')

        # Get deployment
        deployment = get_deployment_by_tech_year(model)

        final_year = years[-1]
        print(f"\nDeployment in {final_year}:")
        for tech in sorted(deployment.keys()):
            print(f"  {tech}: {deployment[tech][final_year]:,.0f} units")

        # Check convergence
        if check_convergence(old_deployment, deployment, tolerance):
            print(f"\n*** CONVERGED after {iteration} iterations ***")
            break

        # Calculate new CAPEX
        capex_by_year = calculate_capex_trajectory(deployment, years)

        print(f"\nNew CAPEX for {final_year}:")
        for tech in sorted(capex_by_year.keys()):
            print(f"  {tech}: €{capex_by_year[tech][final_year]:,.0f}")

        old_deployment = deployment

    else:
        print(f"\n*** Did NOT converge after {max_iterations} iterations ***")

    # Save results
    print_results(model, report_until=2080)
    save_results(model, filename=os.path.join(output_dir, 'adoption_results.csv'), report_until=2100)
    save_summary_aggregated(model, filename=os.path.join(output_dir, 'adoption_summary.csv'), report_until=2100)
    save_cost_breakdown(model, filename=os.path.join(output_dir, 'cost_breakdown.csv'), report_until=2100)
    save_scenario_summary(model, filename=os.path.join(output_dir, 'scenario_summary.csv'))
    save_comfort_target(model, filename=os.path.join(output_dir, 'comfort_target.csv'))

    # Save CAPEX trajectory
    save_capex_trajectory(capex_by_year, years, output_dir)

    # Save deployment trajectory
    save_deployment_trajectory(deployment, years, output_dir)

    print(f"\nResults saved to: {output_dir}")
    return model, capex_by_year


def save_capex_trajectory(capex_by_year, years, output_dir):
    """Save CAPEX evolution to CSV."""
    import pandas as pd

    if capex_by_year is None:
        return

    rows = []
    for tech, year_data in capex_by_year.items():
        row = {'technology': tech}
        for y in years:
            row[str(y)] = round(year_data.get(y, 0), 0)
        rows.append(row)

    df = pd.DataFrame(rows)
    filename = os.path.join(output_dir, 'capex_trajectory.csv')
    df.to_csv(filename, index=False)
    print(f"CAPEX trajectory saved to {filename}")


def save_deployment_trajectory(deployment, years, output_dir):
    """Save deployment evolution to CSV."""
    import pandas as pd

    rows = []
    for tech, year_data in deployment.items():
        row = {'technology': tech}
        for y in years:
            row[str(y)] = round(year_data.get(y, 0), 0)
        rows.append(row)

    df = pd.DataFrame(rows)
    filename = os.path.join(output_dir, 'deployment_trajectory.csv')
    df.to_csv(filename, index=False)
    print(f"Deployment trajectory saved to {filename}")


if __name__ == '__main__':
    run_with_learning()
