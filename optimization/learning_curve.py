"""
Learning curve for endogenous CAPEX calculation.

CAPEX_new = CAPEX_base × (cumulative / baseline_units)^(-b)

where b = -ln(1 - learning_rate) / ln(2)
"""

import math
from data import ARCHETYPES
from model.builder import INITIAL_STOCK

# Learning rates per base technology (from literature)
LEARNING_RATES = {
    'portable_ac': 0.05,   # 5% per doubling (mature tech)
    'split_ac': 0.10,      # 10% per doubling
    'central_ac': 0.10,    # 10% per doubling
    'heat_pump': 0.15,     # 15% per doubling (immature, more learning)
}

# Baseline CAPEX per system (€)
# Baseline system CAPEX (EUR for a nominal 3 kW system). MUST stay consistent with
# data/technologies.py: builder.inv_cost_init divides these by 3 kW, so
#     BASELINE_CAPEX[tech] = 3 x inv_cost[tech]
# Central AC and heat pump carry INCREMENTAL cooling equipment only - the plant
# itself is a heating asset (see the header of data/technologies.py). Previously
# these held full-system prices, which silently overrode the technology definitions
# during learning runs and priced both out of the solution.
BASELINE_CAPEX = {
    'portable_ac': 600,    # 3 x 200
    'split_ac': 1200,      # 3 x 400
    'central_ac': 1800,    # 3 x 600
    'heat_pump': 2400,     # 3 x 800
}


def calculate_baseline_units():
    """Calculate baseline units from building stock and initial penetration."""

    # Separate residential and non-residential stock
    res_stock = sum(
        a['stock'] for a in ARCHETYPES.values()
        if a.get('is_residential', True)
    )
    nonres_stock = sum(
        a['stock'] for a in ARCHETYPES.values()
        if not a.get('is_residential', True)
    )

    # Get penetration rates and tech shares from INITIAL_STOCK
    res_rate = INITIAL_STOCK['residential']['total_rate']
    res_techs = INITIAL_STOCK['residential']['technologies']

    nonres_rate = INITIAL_STOCK['non_residential']['total_rate']
    nonres_techs = INITIAL_STOCK['non_residential']['technologies']

    baseline = {}

    # Residential technologies
    for tech_variant, share in res_techs.items():
        base_tech = tech_variant.rsplit('_', 1)[0]  # 'split_ac_100' -> 'split_ac'
        units = res_stock * res_rate * share
        baseline[base_tech] = baseline.get(base_tech, 0) + units

    # Non-residential technologies
    for tech_variant, share in nonres_techs.items():
        base_tech = tech_variant.rsplit('_', 1)[0]
        units = nonres_stock * nonres_rate * share
        baseline[base_tech] = baseline.get(base_tech, 0) + units

    # Heat pump - minimal existing stock (not in INITIAL_STOCK)
    baseline['heat_pump'] = 5000

    return baseline


# Calculate baseline units on module load
BASELINE_UNITS = calculate_baseline_units()


def learning_exponent(learning_rate):
    """Calculate exponent b from learning rate."""
    return -math.log(1 - learning_rate) / math.log(2)


def calculate_capex(base_tech, cumulative_units):
    """
    Calculate CAPEX given cumulative deployment.

    Args:
        base_tech: 'portable_ac', 'split_ac', 'central_ac', or 'heat_pump'
        cumulative_units: total units deployed (baseline + new)

    Returns:
        New CAPEX in €
    """
    baseline_capex = BASELINE_CAPEX[base_tech]
    baseline_units = BASELINE_UNITS[base_tech]
    lr = LEARNING_RATES[base_tech]

    b = learning_exponent(lr)

    ratio = cumulative_units / baseline_units
    new_capex = baseline_capex * (ratio ** (-b))

    return new_capex


def calculate_all_capex(deployment_by_tech_year):
    """
    Calculate CAPEX for all techs and years given deployment.

    Args:
        deployment_by_tech_year: dict of {base_tech: {year: cumulative_units}}

    Returns:
        dict of {base_tech: {year: capex}}
    """
    capex = {}

    for tech, years_data in deployment_by_tech_year.items():
        if tech not in BASELINE_CAPEX:
            continue

        capex[tech] = {}
        for year, cumulative in years_data.items():
            capex[tech][year] = calculate_capex(tech, cumulative)

    return capex


if __name__ == '__main__':
    print("Baseline units (calculated from building stock):")
    for tech, units in BASELINE_UNITS.items():
        print(f"  {tech}: {units:,.0f}")

    print("\nLearning exponents:")
    for tech, lr in LEARNING_RATES.items():
        b = learning_exponent(lr)
        print(f"  {tech}: LR={lr:.0%}, b={b:.3f}")

    print("\nExample: Split AC cost at different deployment levels")
    baseline = BASELINE_UNITS['split_ac']
    for multiplier in [1, 2, 4, 8]:
        cumulative = baseline * multiplier
        cost = calculate_capex('split_ac', cumulative)
        print(f"  {cumulative:,.0f} units: €{cost:,.0f}")
