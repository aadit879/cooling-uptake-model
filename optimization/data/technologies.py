"""Cooling technology definitions.

COST STRUCTURE (reworked 2026-09-14)
------------------------------------
Every cost used to scale linearly with kW, so the per-kW ranking of technologies was
identical in a 1 kW flat and a 30 kW apartment block - one technology won everywhere
and the model produced a degenerate single-technology mix.

Installation has a large SIZE-INDEPENDENT component (a technician's visit, wall
penetration, refrigerant lines, a plant room), so costs are now split:

    cost = install_fixed  +  (inv_cost + install_var) x kW

    install_fixed : EUR per installation, independent of capacity
    install_var   : EUR per kW of installed capacity

Consequence: fixed costs dominate for small loads (favouring plug-in portables and
simple splits) and are amortised over many kW in large buildings (making central
systems and heat pumps competitive there). Different archetypes therefore choose
different technologies on economic grounds.

Values are ASSUMPTIONS - order-of-magnitude estimates for the Austrian market, not
sourced. Flag as such; the split between fixed and variable is the modelled
mechanism, the exact numbers are a sensitivity.

COOLING COST SHARE
------------------
Share of a technology's equipment cost attributable to COOLING. A reversible heat
pump is bought to HEAT the house - a reversible unit costs only a few percent more
than a heating-only one, and in Vienna heating dominates operation. Charging the
full 800 EUR/kW heat pump against cooling alone is a cost-allocation error, and it
made heat pumps impossible in the model. The literature unit cost stays visible;
only the share attributed to cooling is applied. Cooling-only devices (portable,
split, central AC plant) keep 1.0.

EFFECTIVE FACTOR
----------------
Single-duct portable units exhaust through a window and draw warm outside air back
in, so they deliver materially less cooling than their nameplate and their effective
efficiency is correspondingly lower (the reason the US DOE introduced the CEER metric
and the EU rates single-duct units separately). `effective_factor` applies to BOTH the
cooling actually delivered and, through it, the electricity per unit of useful cooling
- one physical effect, two consequences. 1.0 for ducted/fixed systems.
"""

# Base technologies (without capacity level)
BASE_TECHNOLOGIES = {
    'no_cooling': {
        'name': 'No Cooling',
        'inv_cost': 0,
        'install_cost': 0,
        'install_fixed': 0,
        'install_var': 0,
        'effective_factor': 1.0,
        'cooling_cost_share': 1.0,  # cooling-only device
        'lifetime': 100,
        'cop_2025': 0,
        'cop_improvement': 0,
        'maint': 0,
        'suitable_for': 'all',
    },
    'portable_ac': {
        'name': 'Portable AC',
        'inv_cost': 200,
        'install_cost': 0,        # legacy field, kept = install_fixed/kW-equivalent 0
        'install_fixed': 0,       # plug and play, no installer
        'install_var': 0,
        'effective_factor': 0.65,  # single-duct infiltration + hose losses (CEER-type derating)
        'cooling_cost_share': 1.0,  # cooling-only device
        'lifetime': 10,
        'cop_2025': 2.5,
        'cop_improvement': 0,  # Saturated technology, no improvement
        'maint': 15,
        'suitable_for': 'all',
        # Dwelling-scale: a household buys a unit for its own flat. Cost and
        # capacity are sized per dwelling (peak_kW / dwellings_per_building).
        'per_dwelling': True,
    },
    'split_ac': {
        'name': 'Split AC',
        'inv_cost': 400,
        'install_cost': 500,      # legacy field (per kW); superseded by the split below
        'install_fixed': 700,     # technician visit, wall penetration, refrigerant lines
        'install_var': 150,       # per kW on top of the fixed part
        'effective_factor': 1.0,
        'cooling_cost_share': 1.0,  # cooling-only device
        'lifetime': 15,
        'cop_2025': 4.0,
        'cop_improvement': 0.015,  # Moderate improvement
        'maint': 25,
        # Split units are routinely retrofitted into old buildings (and the ABM
        # simulation allows it); restricting them to post-1981 stock pushed old-MFH
        # households to "no cooling" artificially.
        'suitable_for': 'all',
        'per_dwelling': True,  # one indoor unit per dwelling
    },
    'central_ac': {
        'name': 'Central AC',
        'inv_cost': 600,
        'install_cost': 1500,     # legacy field (per kW); superseded by the split below
        # INCREMENTAL cooling cost for the building plant: in Austrian MFH this is
        # typically a reversible A2W / ground-source plant with concrete-core
        # activation or fan coils, installed for HEATING. Cooling adds distribution
        # and controls, not the plant itself. Charging the whole plant against cooling
        # alone made central systems impossible. Matches 'central_cooling' in the ABM
        # simulation - a landlord/developer decision for the whole building.
        # ASSUMPTION, no source.
        'install_fixed': 2500,    # cooling increment on the building plant
        'install_var': 250,       # distribution per kW
        'effective_factor': 1.0,
        'cooling_cost_share': 1.0,  # cooling-only device
        'lifetime': 20,
        'cop_2025': 4.5,
        'cop_improvement': 0.015,  # Moderate improvement
        'maint': 35,
        'suitable_for': 'mfh',    # building-scale plant: multi-family buildings
        'per_dwelling': False,  # building-scale system
    },
    'heat_pump': {
        'name': 'Heat Pump',
        'inv_cost': 800,
        'install_cost': 2000,     # legacy field (per kW); superseded by the split below
        # INCREMENTAL cooling cost. A reversible air-to-water heat pump is installed
        # to HEAT the house; cooling through the same hydronic circuit costs only the
        # reversing valve, controls and commissioning. Charging the full system against
        # cooling alone made heat pumps impossible. Same meaning as 'heat_pump' in the
        # ABM simulation: whole-house hydronic cooling. ASSUMPTION, no source.
        'install_fixed': 1200,    # cooling increment on an existing/planned HP
        'install_var': 120,
        'effective_factor': 1.0,
        'cooling_cost_share': 0.5,  # heating asset: only the cooling share is charged
        'lifetime': 20,
        'cop_2025': 5.0,
        'cop_improvement': 0.02,  # Faster due to R&D focus
        'maint': 30,
        # Whole-house hydronic cooling: standard in SFH, not available per flat in an
        # MFH (there the hydronic route is the building plant = central_ac).
        'suitable_for': 'sfh',
        'per_dwelling': False,  # whole-building (whole-house) system
    },
}

# Capacity levels (fraction of peak demand)
# portable_ac and split_ac: variable capacity (people may undersize to save money)
# central_ac and heat_pump: always 100% (major investment, sized properly)
VARIABLE_CAPACITY_TECHS = ['portable_ac', 'split_ac']
VARIABLE_CAPACITY_LEVELS = [0.25, 0.50, 0.75, 1.00]
FIXED_CAPACITY_TECHS = ['central_ac', 'heat_pump']

# For backward compatibility
CAPACITY_LEVELS = [0.25, 0.50, 0.75, 1.00]

# Generate technology-capacity combinations
TECHNOLOGIES = {}

# No cooling is special - no capacity levels
TECHNOLOGIES['no_cooling'] = BASE_TECHNOLOGIES['no_cooling'].copy()
TECHNOLOGIES['no_cooling']['capacity_level'] = 0
TECHNOLOGIES['no_cooling']['base_tech'] = 'no_cooling'

# Variable capacity technologies (portable_ac, split_ac): 4 levels each
for tech_id in VARIABLE_CAPACITY_TECHS:
    tech_data = BASE_TECHNOLOGIES[tech_id]
    for cap_level in VARIABLE_CAPACITY_LEVELS:
        variant_id = f"{tech_id}_{int(cap_level*100)}"
        TECHNOLOGIES[variant_id] = tech_data.copy()
        TECHNOLOGIES[variant_id]['capacity_level'] = cap_level
        TECHNOLOGIES[variant_id]['base_tech'] = tech_id
        TECHNOLOGIES[variant_id]['name'] = f"{tech_data['name']} ({int(cap_level*100)}%)"

# Fixed capacity technologies (central_ac, heat_pump): 100% only
for tech_id in FIXED_CAPACITY_TECHS:
    tech_data = BASE_TECHNOLOGIES[tech_id]
    variant_id = f"{tech_id}_100"
    TECHNOLOGIES[variant_id] = tech_data.copy()
    TECHNOLOGIES[variant_id]['capacity_level'] = 1.0
    TECHNOLOGIES[variant_id]['base_tech'] = tech_id
    TECHNOLOGIES[variant_id]['name'] = f"{tech_data['name']} (100%)"


def get_cop(tech_id, year, base_year=2025):
    """Get COP for a technology in a given year (improves over time)."""
    tech = TECHNOLOGIES[tech_id]
    cop_base = tech['cop_2025']
    improvement = tech['cop_improvement']
    return cop_base * (1 + improvement) ** (year - base_year)


def get_base_tech(tech_id):
    """Get base technology name from variant ID."""
    return TECHNOLOGIES[tech_id].get('base_tech', tech_id)
