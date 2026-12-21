"""Model builder - assembles the optimization model."""

import math
from pyomo.environ import (
    ConcreteModel, Set, Param, Var, Objective,
    NonNegativeReals, minimize, value
)

from data import (
    TECHNOLOGIES, ARCHETYPES, ARCHETYPE_SHARES, DIFFUSION_MULTIPLIERS,
    SEGMENTS, COMFORT_CATEGORIES, get_cop, CAPACITY_LEVELS,
    get_archetypes_for_year
)
from .constraints import add_constraints
from .objective import add_objective

# =============================================================================
# INITIAL STOCK (existing cooling equipment at model start)
# =============================================================================
# - 2.03% of total residential buildings have cooling
#   Split 50-50 between high and mid income (1.015% of total each)
#   Technology split: 30% split_ac, 70% portable_ac
# - 20% of total non-residential buildings have cooling (all central_ac)
# - Expiry spread across years (equipment installed at different times)
INITIAL_STOCK = {
    'residential': {
        # 10% of residential have AC (Statistik Austria 2025)
        # Source: https://www.statistik.at/fileadmin/pages/100/10SanierungsmassnahmenKlimaanlagen20182024.ods
        'total_rate': 0.10,
        'segments': ['high', 'mid'],  # Split 50-50
        'technologies': {
            'split_ac_100': 0.30,
            'portable_ac_100': 0.70
        }
    },
    'non_residential': {
        'total_rate': 0.20,  # 20% of total non-residential
        'segments': ['high'],  # Single segment (100% of stock)
        'technologies': {
            'central_ac_100': 1.0
        }
    }
}
# Expiry schedule: {year: fraction_that_expires_after_this_year}
# 50% expires after 2030, remaining 50% expires after 2035
INITIAL_STOCK_EXPIRY = {2030: 0.5, 2035: 0.5}


def get_initial_stock_remaining(year):
    """Get fraction of initial stock still active in a given year."""
    remaining = 1.0
    for expiry_year, fraction in INITIAL_STOCK_EXPIRY.items():
        if year > expiry_year:
            remaining -= fraction
    return max(0.0, remaining)


def s_curve_diffusion(year, start_year=2025, min_rate=0.05, max_rate=0.25,
                      midpoint_year=2037, steepness=0.3):
    """
    Calculate diffusion limit using logistic S-curve.

    Args:
        year: Current year
        start_year: First year of model
        min_rate: Minimum diffusion rate (early years)
        max_rate: Maximum diffusion rate (mature market)
        midpoint_year: Year at which diffusion is halfway between min and max
        steepness: How fast the curve transitions (higher = steeper)

    Returns:
        Diffusion rate for that year (0-1)
    """
    # Logistic function: L / (1 + e^(-k*(t-t0)))
    # Shifted to go from min_rate to max_rate
    L = max_rate - min_rate
    k = steepness
    t0 = midpoint_year

    logistic = L / (1 + math.exp(-k * (year - t0)))
    return min_rate + logistic


def create_model(
    years,
    comfort_category='II',
    elec_price=0.25,
    diffusion_min=0.05,
    diffusion_max=0.25,
    diffusion_midpoint=2037,
    diffusion_steepness=0.3,
    climate_trend=0.01,
    capex_by_year=None
):
    """
    Create the cooling optimization model.

    Args:
        years: List of years [2025, 2030, ...]
        comfort_category: EN 16798 category ('I', 'II', 'III')
        elec_price: Electricity price (€/kWh)
        diffusion_min: Min diffusion rate in early years (0-1)
        diffusion_max: Max diffusion rate in mature market (0-1)
        diffusion_midpoint: Year at which diffusion is halfway
        diffusion_steepness: How fast the S-curve transitions
        climate_trend: Annual increase in cooling need
        capex_by_year: Optional dict {base_tech: {year: capex}} for time-varying CAPEX.
                       If None, uses flat baseline costs from TECHNOLOGIES.

    Returns:
        Pyomo ConcreteModel
    """
    m = ConcreteModel("CoolingOptimization")

    # Store diffusion parameters for later use
    diffusion_params = {
        'min_rate': diffusion_min,
        'max_rate': diffusion_max,
        'midpoint_year': diffusion_midpoint,
        'steepness': diffusion_steepness
    }

    comfort = COMFORT_CATEGORIES[comfort_category]
    print(f"\nEN 16798 Category {comfort_category}: {comfort['name']}")
    print(f"Diffusion rate: {diffusion_min*100:.0f}% (2025) -> {diffusion_max*100:.0f}% (2050) [S-curve]")
    print(f"Technologies: {len(TECHNOLOGIES)} (including capacity variants)")

    # =========================================================================
    # SETS
    # =========================================================================
    m.Y = Set(initialize=years)
    m.T = Set(initialize=TECHNOLOGIES.keys())
    m.A = Set(initialize=ARCHETYPES.keys())
    m.S = Set(initialize=SEGMENTS.keys())
    m.C = Set(initialize=CAPACITY_LEVELS)  # Capacity levels: 0.25, 0.50, 0.75, 1.00

    # =========================================================================
    # PARAMETERS
    # =========================================================================
    _add_parameters(m, years, elec_price, diffusion_params, climate_trend, capex_by_year)

    # =========================================================================
    # VARIABLES
    # =========================================================================
    _add_variables(m)

    # =========================================================================
    # CONSTRAINTS
    # =========================================================================
    add_constraints(m)

    # =========================================================================
    # OBJECTIVE
    # =========================================================================
    add_objective(m, years)

    return m


def _add_parameters(m, years, elec_price, diffusion_params, climate_trend, capex_by_year=None):
    """Add all parameters to the model."""

    # Technology parameters - time-varying for endogenous learning
    def inv_cost_init(m, t, y):
        """Get investment cost for technology t in year y."""
        base_tech = TECHNOLOGIES[t].get('base_tech', t)
        cap_level = TECHNOLOGIES[t].get('capacity_level', 1.0)

        if capex_by_year and base_tech in capex_by_year and y in capex_by_year[base_tech]:
            # Use provided CAPEX (system cost in €)
            system_capex = capex_by_year[base_tech][y]
            # Convert to €/kW (assume 3kW system)
            if cap_level > 0:
                # cost allocation: only the cooling share of a heating asset
                return (system_capex * TECHNOLOGIES[t].get('cooling_cost_share', 1.0)
                        / (3.0 * cap_level))
            return 0
        else:
            # Use baseline from TECHNOLOGIES
            return TECHNOLOGIES[t]['inv_cost'] * TECHNOLOGIES[t].get('cooling_cost_share', 1.0)

    m.inv_cost = Param(m.T, m.Y, initialize=inv_cost_init)
    # Installation is split into a size-independent part (EUR per installation) and a
    # per-kW part, so the technology ranking differs between a small flat and a large
    # building instead of being identical everywhere (see data/technologies.py).
    m.install_cost = Param(m.T, m.Y, initialize=lambda m, t, y: TECHNOLOGIES[t]['install_var'])
    m.install_fixed = Param(m.T, initialize={t: TECHNOLOGIES[t]['install_fixed'] for t in TECHNOLOGIES})
    # Useful cooling actually delivered per kW of nameplate (single-duct portables
    # lose ~35% to infiltration; ducted systems 1.0)
    m.eff_factor = Param(m.T, initialize={t: TECHNOLOGIES[t]['effective_factor'] for t in TECHNOLOGIES})
    m.lifetime = Param(m.T, initialize={t: TECHNOLOGIES[t]['lifetime'] for t in TECHNOLOGIES})
    m.maint = Param(m.T, initialize={t: TECHNOLOGIES[t]['maint'] for t in TECHNOLOGIES})
    m.cap_level = Param(m.T, initialize={t: TECHNOLOGIES[t]['capacity_level'] for t in TECHNOLOGIES})

    # Suitability constraints:
    # - Old buildings (pre-1981) can only use portable_ac
    # - Non-residential: only central_ac and heat_pump
    # - central_ac only for MFH or non-residential
    def suitability_init(m, t, a):
        tech = TECHNOLOGIES[t]
        tech_suit = tech['suitable_for']
        base_tech = tech['base_tech']
        is_new = ARCHETYPES[a]['is_new']
        is_residential = ARCHETYPES[a].get('is_residential', True)
        is_mfh = 'MFH' in a

        # Non-residential: only central_ac and heat_pump
        if not is_residential:
            if base_tech not in ['central_ac', 'heat_pump']:
                return 0
            # Non-residential is always "new enough" for any tech
            return 1

        # Residential suitability rules
        if tech_suit == 'all':
            return 1
        elif tech_suit == 'new' and is_new:
            return 1
        elif tech_suit == 'mfh_new' and is_new and is_mfh:
            return 1
        # Building-type rules mirroring the ABM simulation: whole-house hydronic
        # cooling (heat pump) belongs to single-family houses; the building-scale
        # plant (central) belongs to multi-family buildings.
        elif tech_suit == 'sfh' and not is_mfh:
            return 1
        elif tech_suit == 'mfh' and is_mfh:
            return 1
        return 0
    m.suitable = Param(m.T, m.A, initialize=suitability_init)

    # Archetype parameters (static - don't change with climate)
    m.stock = Param(m.A, initialize={a: ARCHETYPES[a]['stock'] for a in ARCHETYPES})

    # Decision unit per technology: dwelling-scale technologies (portable/split AC)
    # are sized and priced per dwelling, building-scale ones (central AC, heat pump)
    # per building. m.units = number of decision units per building.
    def units_init(m, t, a):
        if TECHNOLOGIES[t].get('per_dwelling', False):
            return ARCHETYPES[a].get('dwellings_per_building', 1.0)
        return 1.0
    m.units = Param(m.T, m.A, initialize=units_init)

    # Time-varying archetype parameters (change with climate period)
    def peak_kW_init(m, a, y):
        archetypes = get_archetypes_for_year(y)
        return archetypes[a]['peak_cooling_kW']
    m.peak_kW = Param(m.A, m.Y, initialize=peak_kW_init)

    def hours_with_cooling_init(m, a, y):
        archetypes = get_archetypes_for_year(y)
        return archetypes[a]['hours_with_cooling']
    m.hours_with_cooling = Param(m.A, m.Y, initialize=hours_with_cooling_init)

    def overheating_hours_no_cooling_init(m, a, y):
        archetypes = get_archetypes_for_year(y)
        return archetypes[a].get('overheating_hours_no_cooling', archetypes[a]['hours_with_cooling'])
    m.overheating_hours_no_cooling = Param(m.A, m.Y, initialize=overheating_hours_no_cooling_init)

    # Degree-hour (Kh) discomfort: severity-weighted metric used by the objective
    def overheating_kh_no_cooling_init(m, a, y):
        archetypes = get_archetypes_for_year(y)
        return archetypes[a].get('overheating_kh_no_cooling',
                                 archetypes[a].get('overheating_hours_no_cooling', archetypes[a]['hours_with_cooling']) * 2.5)
    m.overheating_kh_no_cooling = Param(m.A, m.Y, initialize=overheating_kh_no_cooling_init)

    def kh_unmet_init(m, a, c, y):
        archetypes = get_archetypes_for_year(y)
        return archetypes[a].get(f'kh_unmet_by_{int(c*100)}', 0)
    m.kh_unmet = Param(m.A, m.C, m.Y, initialize=kh_unmet_init)

    # Hours unmet BY each capacity level per archetype (time-varying)
    def hours_unmet_init(m, a, c, y):
        archetypes = get_archetypes_for_year(y)
        cap_key = f'hours_unmet_by_{int(c*100)}'
        return archetypes[a].get(cap_key, 0)
    m.hours_unmet = Param(m.A, m.C, m.Y, initialize=hours_unmet_init)

    # Cooling energy delivered BY each capacity level (kWh/year) (time-varying)
    def cooling_kwh_init(m, a, c, y):
        archetypes = get_archetypes_for_year(y)
        cap_key = f'cooling_kwh_by_{int(c*100)}'
        return archetypes[a].get(cap_key, 0)
    m.cooling_kwh = Param(m.A, m.C, m.Y, initialize=cooling_kwh_init)

    # Segment parameters
    m.seg_share = Param(m.A, m.S, initialize=lambda m, a, s: ARCHETYPE_SHARES[a][s])
    m.discount = Param(m.S, initialize={s: SEGMENTS[s]['discount_rate'] for s in SEGMENTS})
    m.penalty = Param(m.S, initialize={s: SEGMENTS[s]['penalty'] for s in SEGMENTS})

    # Economic parameters
    m.elec_price = Param(initialize=elec_price)

    # Diffusion limit (S-curve, archetype-specific)
    # Old buildings adopt slower, new buildings adopt faster
    # Residential multipliers increase after 2050 to reach 1.0 by 2080
    def diffusion_init(m, a, y):
        base_rate = s_curve_diffusion(
            year=y,
            min_rate=diffusion_params['min_rate'],
            max_rate=diffusion_params['max_rate'],
            midpoint_year=diffusion_params['midpoint_year'],
            steepness=diffusion_params['steepness']
        )
        base_multiplier = DIFFUSION_MULTIPLIERS.get(a, 1.0)

        # Time-varying multiplier for residential buildings with low multipliers
        is_residential = ARCHETYPES[a].get('is_residential', True)
        target_multiplier = 1.4  # Target by 2080
        if is_residential and base_multiplier < target_multiplier:
            # Increase multiplier from base to 0.8 between 2050 and 2080
            if y <= 2050:
                multiplier = base_multiplier
            elif y >= 2080:
                multiplier = target_multiplier
            else:
                progress = (y - 2050) / (2080 - 2050)
                multiplier = base_multiplier + progress * (target_multiplier - base_multiplier)
        else:
            multiplier = base_multiplier

        # Cap at 1.0 (can't adopt more than 100% per year)
        return min(base_rate * multiplier, 1.0)
    m.max_new_adopt = Param(m.A, m.Y, initialize=diffusion_init)

    # Climate trend factor per year
    def climate_factor_init(m, y):
        return 1 + climate_trend * (y - years[0])
    m.climate_factor = Param(m.Y, initialize=climate_factor_init)

    # Initial stock (existing cooling equipment)
    # Returns the fraction of segment s in archetype a that has technology t
    def initial_active_init(m, t, a, s):
        is_res = ARCHETYPES[a].get('is_residential', True)
        config = INITIAL_STOCK['residential' if is_res else 'non_residential']

        # Check if this segment has initial stock
        if s not in config['segments']:
            return 0.0

        # Check if this technology is part of initial stock
        tech_share = config['technologies'].get(t, 0.0)
        if tech_share == 0:
            return 0.0

        # Get segment share for this archetype
        seg_share = ARCHETYPE_SHARES[a][s]
        if seg_share == 0:
            return 0.0

        # Calculate rate:
        # - total_rate = % of TOTAL buildings with cooling
        # - Split equally among segments in the list
        # - Divide by seg_share to convert to % of segment
        # - Multiply by tech_share for technology split
        n_segments = len(config['segments'])
        rate_of_total = config['total_rate'] / n_segments  # e.g., 1.015% of total per segment
        rate_in_segment = rate_of_total / seg_share  # convert to % of segment
        return rate_in_segment * tech_share
    m.initial_active = Param(m.T, m.A, m.S, initialize=initial_active_init)

    # Fraction of initial stock remaining per year (accounts for staggered expiry)
    def initial_remaining_init(m, y):
        return get_initial_stock_remaining(y)
    m.initial_remaining = Param(m.Y, initialize=initial_remaining_init)


def _add_variables(m):
    """Add all decision variables to the model."""

    # Fraction of segment adopting technology t in year y (NEW adoptions)
    m.adopt_frac = Var(m.T, m.A, m.S, m.Y, domain=NonNegativeReals, bounds=(0, 1))

    # Cumulative adoption (sum of all years up to y)
    # No upper bound - can exceed 100% with replacements
    m.cumul_adopt = Var(m.T, m.A, m.S, m.Y, domain=NonNegativeReals, bounds=(0, None))

    # Active adoption (within lifetime)
    m.active_frac = Var(m.T, m.A, m.S, m.Y, domain=NonNegativeReals, bounds=(0, 1))

    # Fraction that CONTINUES with the same technology from the previous period.
    # Bounded by what the cell had before and what it has now (see constraints), so
    # it measures like-for-like replacement. Replacements pay only a share of the
    # fixed installation cost (the wall penetration, pipework and cabling already
    # exist), which the optimizer exploits on its own - technology inertia emerges
    # from cost rather than being imposed.
    m.continuing = Var(m.T, m.A, m.S, m.Y, domain=NonNegativeReals, bounds=(0, 1))
