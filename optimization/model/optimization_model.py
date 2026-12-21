"""
Optimization model for cooling technology adoption with policy targets.

Minimizes total cost subject to:
- Policy target: X% of buildings must have cooling by target year
- Diffusion limit: max new adoption per year (S-curve)
- Suitability: old buildings can only use portable AC
- Total adoption <= 100% per (archetype, segment)
"""

import math
from pyomo.environ import (
    ConcreteModel, Set, Param, Var, Objective, Constraint,
    NonNegativeReals, minimize, value, SolverFactory
)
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


def create_optimization_model(
    years,
    target_year=2050,
    target_pct=1.0,
    elec_price=0.10,
    diffusion_min=0.05,
    diffusion_max=0.25,
    diffusion_midpoint=2037,
    diffusion_steepness=0.3,
    climate_trend=0.01
):
    """
    Create optimization model with policy target.

    Args:
        years: List of years [2025, 2030, ...]
        target_year: Year by which target must be met
        target_pct: Fraction of buildings that must have cooling (0-1)
        elec_price: Electricity price (EUR/kWh)
        diffusion_min/max/midpoint/steepness: S-curve parameters
        climate_trend: Annual increase in cooling need

    Returns:
        Pyomo ConcreteModel
    """
    m = ConcreteModel("CoolingAdoption")

    # =========================================================================
    # SETS
    # =========================================================================
    m.Y = Set(initialize=years)
    m.T = Set(initialize=[t for t in TECHNOLOGIES.keys() if t != 'no_cooling'])
    m.A = Set(initialize=ARCHETYPES.keys())
    m.S = Set(initialize=SEGMENTS.keys())

    # =========================================================================
    # PARAMETERS
    # =========================================================================

    # Technology parameters
    m.inv_cost = Param(m.T, initialize={t: TECHNOLOGIES[t]['inv_cost'] for t in m.T})
    m.install_cost = Param(m.T, initialize={t: TECHNOLOGIES[t]['install_cost'] for t in m.T})
    m.lifetime = Param(m.T, initialize={t: TECHNOLOGIES[t]['lifetime'] for t in m.T})
    m.maint = Param(m.T, initialize={t: TECHNOLOGIES[t]['maint'] for t in m.T})
    m.cap_level = Param(m.T, initialize={t: TECHNOLOGIES[t]['capacity_level'] for t in m.T})

    # Suitability (0 or 1)
    def suitability_init(m, t, a):
        tech_suit = TECHNOLOGIES[t]['suitable_for']
        is_new = ARCHETYPES[a]['is_new']
        if tech_suit == 'all':
            return 1
        elif tech_suit == 'new' and is_new:
            return 1
        return 0
    m.suitable = Param(m.T, m.A, initialize=suitability_init)

    # Archetype parameters
    m.stock = Param(m.A, initialize={a: ARCHETYPES[a]['stock'] for a in ARCHETYPES})
    m.peak_kW = Param(m.A, initialize={a: ARCHETYPES[a]['peak_cooling_kW'] for a in ARCHETYPES})

    # Segment parameters
    m.seg_share = Param(m.A, m.S, initialize=lambda m, a, s: ARCHETYPE_SHARES[a][s])
    m.discount = Param(m.S, initialize={s: SEGMENTS[s]['discount_rate'] for s in SEGMENTS})
    m.penalty = Param(m.S, initialize={s: SEGMENTS[s]['penalty'] for s in SEGMENTS})

    # Economic parameters
    m.elec_price = Param(initialize=elec_price)
    m.target_pct = Param(initialize=target_pct)
    m.target_year = Param(initialize=target_year)

    # Diffusion limit per year
    def diffusion_init(m, y):
        return s_curve_diffusion(
            year=y,
            min_rate=diffusion_min,
            max_rate=diffusion_max,
            midpoint_year=diffusion_midpoint,
            steepness=diffusion_steepness
        )
    m.max_new_adopt = Param(m.Y, initialize=diffusion_init)

    # Climate factor per year
    def climate_init(m, y):
        return 1 + climate_trend * (y - years[0])
    m.climate_factor = Param(m.Y, initialize=climate_init)

    # Hours with cooling per archetype
    m.hours_with_cooling = Param(m.A, initialize={a: ARCHETYPES[a]['hours_with_cooling'] for a in ARCHETYPES})

    # Hours unmet by capacity level
    def hours_unmet_init(m, a, t):
        cap_level = TECHNOLOGIES[t]['capacity_level']
        key = f'hours_unmet_by_{int(cap_level * 100)}'
        return ARCHETYPES[a].get(key, 0)
    m.hours_unmet = Param(m.A, m.T, initialize=hours_unmet_init)

    # Cooling kWh by capacity level
    def cooling_kwh_init(m, a, t):
        cap_level = TECHNOLOGIES[t]['capacity_level']
        key = f'cooling_kwh_by_{int(cap_level * 100)}'
        return ARCHETYPES[a].get(key, 0)
    m.cooling_kwh = Param(m.A, m.T, initialize=cooling_kwh_init)

    # COP by technology and year (pre-calculated)
    def cop_init(m, t, y):
        return get_cop(t, y)
    m.cop = Param(m.T, m.Y, initialize=cop_init)

    # =========================================================================
    # VARIABLES
    # =========================================================================

    # Fraction of (archetype, segment) that adopts technology t in year y
    m.adopt = Var(m.T, m.A, m.S, m.Y, domain=NonNegativeReals, bounds=(0, 1))

    # =========================================================================
    # CONSTRAINTS
    # =========================================================================

    # 1. Suitability: can only adopt if suitable
    def suitability_rule(m, t, a, s, y):
        return m.adopt[t, a, s, y] <= m.suitable[t, a]
    m.suit_constr = Constraint(m.T, m.A, m.S, m.Y, rule=suitability_rule)

    # 2. Diffusion limit: total new adoption per year <= limit
    def diffusion_rule(m, a, s, y):
        return sum(m.adopt[t, a, s, y] for t in m.T) <= m.max_new_adopt[y]
    m.diff_constr = Constraint(m.A, m.S, m.Y, rule=diffusion_rule)

    # 3. Total cumulative adoption <= 100%
    def total_adopt_rule(m, a, s, y):
        return sum(
            m.adopt[t, a, s, y_past]
            for t in m.T
            for y_past in m.Y if y_past <= y
        ) <= 1.0
    m.total_constr = Constraint(m.A, m.S, m.Y, rule=total_adopt_rule)

    # 4. Policy target: by target_year, X% of buildings must have cooling
    def policy_target_rule(m):
        # Total buildings with cooling by target year
        total_with_cooling = sum(
            m.stock[a] * m.seg_share[a, s] * sum(
                m.adopt[t, a, s, y]
                for t in m.T
                for y in m.Y if y <= target_year
            )
            for a in m.A
            for s in m.S
        )
        # Total buildings
        total_buildings = sum(
            m.stock[a] * m.seg_share[a, s]
            for a in m.A
            for s in m.S
        )
        return total_with_cooling >= target_pct * total_buildings
    m.policy_constr = Constraint(rule=policy_target_rule)

    # =========================================================================
    # OBJECTIVE: Minimize total cost
    # =========================================================================
    def cost_rule(m):
        total = 0
        base_year = years[0]

        for a in m.A:
            for s in m.S:
                n_bldg = m.stock[a] * m.seg_share[a, s]
                r = value(m.discount[s])

                for y in m.Y:
                    # Discount factor
                    df = (1 + r) ** (-(y - base_year))
                    cf = value(m.climate_factor[y])

                    for t in m.T:
                        cap_level = value(m.cap_level[t])
                        peak = value(m.peak_kW[a])
                        capacity_kW = cap_level * peak

                        # Investment (annualized) - charged for lifetime years
                        inv_total = capacity_kW * (value(m.inv_cost[t]) + value(m.install_cost[t]))
                        lifetime = value(m.lifetime[t])
                        crf = capital_recovery_factor(r, lifetime)
                        inv_annual = inv_total * crf

                        # Maintenance (annual)
                        maint_annual = capacity_kW * value(m.maint[t])

                        # Electricity (annual)
                        cooling_kwh = value(m.cooling_kwh[a, t]) * cf
                        cop = value(m.cop[t, y])
                        if cop > 0:
                            elec_annual = (cooling_kwh / cop) * value(m.elec_price)
                        else:
                            elec_annual = 0

                        # Discomfort penalty (annual)
                        hours_unmet = value(m.hours_unmet[a, t]) * cf
                        penalty_annual = hours_unmet * value(m.penalty[s])

                        # Total annual cost per building
                        annual_cost = inv_annual + maint_annual + elec_annual + penalty_annual

                        # Cost for this adoption:
                        # adopted fraction * buildings * annual cost * lifetime years * discount
                        # We charge the full lifetime cost at adoption time (NPV)
                        lifetime_cost = annual_cost * lifetime
                        total += df * m.adopt[t, a, s, y] * n_bldg * lifetime_cost

                # Penalty for buildings without cooling
                for y in m.Y:
                    df = (1 + r) ** (-(y - base_year))
                    cf = value(m.climate_factor[y])
                    hours_no_cooling = value(m.hours_with_cooling[a])
                    penalty_no_cooling = hours_no_cooling * cf * value(m.penalty[s])

                    # Fraction without cooling in year y
                    frac_with_cooling = sum(
                        m.adopt[t, a, s, y_past]
                        for t in m.T
                        for y_past in m.Y if y_past <= y
                    )
                    frac_without = 1 - frac_with_cooling

                    # Charge penalty for 5 years (period length)
                    total += df * frac_without * n_bldg * penalty_no_cooling * 5

        return total

    m.cost = Objective(rule=cost_rule, sense=minimize)

    return m


def solve_model(model, solver='gurobi'):
    """Solve the optimization model."""
    opt = SolverFactory(solver)
    if solver == 'gurobi':
        opt.options['OutputFlag'] = 1
    results = opt.solve(model, tee=True)
    return results


def print_results(model, report_until=2050):
    """Print optimization results."""
    print("\n" + "="*80)
    print("OPTIMIZATION RESULTS")
    print("="*80)

    print(f"\nTotal Cost (NPV): EUR {value(model.cost):,.0f}")

    # Filter years
    years = [y for y in sorted(model.Y) if y <= report_until]

    print(f"\n{'Year':<6} {'Archetype':<15} {'Segment':<8} {'Technology':<18} {'Adopt%':<8}")
    print("-"*60)

    for y in years:
        for a in sorted(model.A):
            for s in model.S:
                for t in model.T:
                    adopt = value(model.adopt[t, a, s, y])
                    if adopt > 0.001:
                        print(f"{y:<6} {a:<15} {s:<8} {t:<18} {adopt*100:<8.1f}")

    # Summary by year
    print(f"\n--- CUMULATIVE ADOPTION BY YEAR ---")
    total_buildings = sum(value(model.stock[a]) * value(model.seg_share[a, s])
                         for a in model.A for s in model.S)

    for y in years:
        total_adopted = sum(
            value(model.stock[a]) * value(model.seg_share[a, s]) *
            sum(value(model.adopt[t, a, s, y_past])
                for t in model.T
                for y_past in model.Y if y_past <= y)
            for a in model.A
            for s in model.S
        )
        pct = total_adopted / total_buildings * 100
        print(f"{y}: {pct:.1f}% ({total_adopted:,.0f} buildings)")


def save_results(model, filename='output/optimization_results.csv', report_until=2050):
    """Save results to CSV."""
    import pandas as pd
    import os

    data = []
    years = [y for y in sorted(model.Y) if y <= report_until]

    for y in years:
        for a in model.A:
            for s in model.S:
                for t in model.T:
                    adopt = value(model.adopt[t, a, s, y])
                    if adopt > 0.001:
                        n_bldg = value(model.stock[a]) * value(model.seg_share[a, s]) * adopt
                        data.append({
                            'year': y,
                            'archetype': a,
                            'segment': s,
                            'technology': t,
                            'adoption_pct': adopt * 100,
                            'buildings': n_bldg
                        })

    df = pd.DataFrame(data)
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    df.to_csv(filename, index=False)
    print(f"\nResults saved to {filename}")
