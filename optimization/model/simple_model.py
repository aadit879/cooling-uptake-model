"""Simple year-by-year cooling adoption model.

For each (archetype, segment, year):
1. Calculate annual cost per building for each technology
2. Pick the cheapest
3. Apply diffusion limit

No optimization needed - just calculation.
"""

import math
from data import (
    TECHNOLOGIES, ARCHETYPES, ARCHETYPE_SHARES,
    SEGMENTS, get_cop, CAPACITY_LEVELS
)


def capital_recovery_factor(r, n):
    """Calculate CRF for annualizing investment."""
    if r == 0:
        return 1.0 / n
    return r * (1 + r)**n / ((1 + r)**n - 1)


def s_curve_diffusion(year, start_year=2025, min_rate=0.05, max_rate=0.25,
                      midpoint_year=2037, steepness=0.3):
    """Calculate diffusion limit using logistic S-curve."""
    L = max_rate - min_rate
    k = steepness
    t0 = midpoint_year
    logistic = L / (1 + math.exp(-k * (year - t0)))
    return min_rate + logistic


def calculate_annual_cost(tech_id, archetype_id, segment_id, year, elec_price, climate_factor=1.0):
    """
    Calculate annual cost per building for a technology.

    Returns dict with cost breakdown and total.
    """
    tech = TECHNOLOGIES[tech_id]
    arch = ARCHETYPES[archetype_id]
    seg = SEGMENTS[segment_id]

    # Check suitability
    suitable = tech['suitable_for']
    is_new = arch['is_new']
    if suitable == 'new' and not is_new:
        return None  # Not applicable

    cap_level = tech['capacity_level']

    # No cooling case
    if cap_level == 0:
        hours_unmet = arch['hours_with_cooling']
        penalty = hours_unmet * climate_factor * seg['penalty']
        return {
            'investment': 0,
            'maintenance': 0,
            'electricity': 0,
            'penalty': penalty,
            'total': penalty
        }

    # Calculate capacity in kW
    peak_kW = arch['peak_cooling_kW']
    capacity_kW = cap_level * peak_kW

    # Investment (annualized)
    inv_total = capacity_kW * (tech['inv_cost'] + tech['install_cost'])
    r = seg['discount_rate']
    lifetime = tech['lifetime']
    crf = capital_recovery_factor(r, lifetime)
    investment = inv_total * crf

    # Maintenance
    maintenance = capacity_kW * tech['maint']

    # Electricity
    cap_key = f'cooling_kwh_by_{int(cap_level * 100)}'
    cooling_kwh = arch.get(cap_key, 0) * climate_factor
    cop = get_cop(tech_id, year)
    if cop > 0:
        elec_kwh = cooling_kwh / cop
        electricity = elec_kwh * elec_price
    else:
        electricity = 0

    # Discomfort penalty
    unmet_key = f'hours_unmet_by_{int(cap_level * 100)}'
    hours_unmet = arch.get(unmet_key, 0) * climate_factor
    penalty = hours_unmet * seg['penalty']

    total = investment + maintenance + electricity + penalty

    return {
        'investment': investment,
        'maintenance': maintenance,
        'electricity': electricity,
        'penalty': penalty,
        'total': total
    }


def find_cheapest_technology(archetype_id, segment_id, year, elec_price, climate_factor=1.0):
    """
    Find the cheapest technology for a given archetype/segment/year.

    Returns (tech_id, cost_breakdown) or (None, None) if nothing applicable.
    """
    best_tech = None
    best_cost = None
    best_breakdown = None

    for tech_id in TECHNOLOGIES:
        breakdown = calculate_annual_cost(
            tech_id, archetype_id, segment_id, year, elec_price, climate_factor
        )

        if breakdown is None:
            continue  # Not applicable

        if best_cost is None or breakdown['total'] < best_cost:
            best_tech = tech_id
            best_cost = breakdown['total']
            best_breakdown = breakdown

    return best_tech, best_breakdown


def run_simple_model(
    years,
    elec_price=0.10,
    diffusion_min=0.05,
    diffusion_max=0.25,
    diffusion_midpoint=2037,
    diffusion_steepness=0.3,
    climate_trend=0.01
):
    """
    Run the simple year-by-year adoption model.

    Returns list of adoption results.
    """
    results = []

    for year in years:
        # Diffusion limit for this year
        diffusion_limit = s_curve_diffusion(
            year,
            min_rate=diffusion_min,
            max_rate=diffusion_max,
            midpoint_year=diffusion_midpoint,
            steepness=diffusion_steepness
        )

        # Climate factor
        climate_factor = 1 + climate_trend * (year - years[0])

        for arch_id in ARCHETYPES:
            for seg_id in SEGMENTS:
                # Find cheapest technology
                best_tech, breakdown = find_cheapest_technology(
                    arch_id, seg_id, year, elec_price, climate_factor
                )

                if best_tech is None:
                    continue

                # Apply diffusion limit (only for actual cooling, not no_cooling)
                if best_tech == 'no_cooling':
                    adoption_pct = 0
                else:
                    adoption_pct = diffusion_limit * 100

                # Calculate number of buildings
                stock = ARCHETYPES[arch_id]['stock']
                seg_share = ARCHETYPE_SHARES[arch_id][seg_id]
                n_buildings = stock * seg_share * (adoption_pct / 100)

                results.append({
                    'year': year,
                    'archetype': arch_id,
                    'segment': seg_id,
                    'best_technology': best_tech,
                    'adoption_pct': adoption_pct,
                    'buildings': n_buildings,
                    'annual_cost_per_building': breakdown['total'],
                    'investment': breakdown['investment'],
                    'maintenance': breakdown['maintenance'],
                    'electricity': breakdown['electricity'],
                    'penalty': breakdown['penalty'],
                    'diffusion_limit': diffusion_limit * 100,
                    'climate_factor': climate_factor
                })

    return results


def print_simple_results(results, report_until=2050):
    """Print results to console."""
    print("\n" + "="*80)
    print("SIMPLE MODEL RESULTS")
    print("="*80)

    # Filter years
    results = [r for r in results if r['year'] <= report_until]

    print(f"\n{'Year':<6} {'Archetype':<15} {'Segment':<8} {'Best Tech':<18} {'Adopt%':<8} {'Cost/bldg':<10}")
    print("-" * 80)

    for r in results:
        print(f"{r['year']:<6} {r['archetype']:<15} {r['segment']:<8} "
              f"{r['best_technology']:<18} {r['adoption_pct']:<8.1f} "
              f"{r['annual_cost_per_building']:<10.1f}")


def save_simple_results(results, filename='output/simple_results.csv', report_until=2050):
    """Save results to CSV."""
    import pandas as pd
    import os

    # Filter years
    results = [r for r in results if r['year'] <= report_until]

    df = pd.DataFrame(results)

    # Ensure directory exists
    os.makedirs(os.path.dirname(filename), exist_ok=True)

    df.to_csv(filename, index=False)
    print(f"\nResults saved to {filename}")
