"""Model constraints."""

import os

from pyomo.environ import Constraint, NonNegativeReals, Var, value
from data import TECHNOLOGIES
from data.archetypes import ARCHETYPES

# Equity target (optional): from COMFORT_FLOOR_YEAR on, no residential household may
# be left with more than COMFORT_FLOOR degree-hours above 26 C per year. Soft
# constraint: violations are possible but priced at COMFORT_FLOOR_VIOLATION_EUR
# per Kh (far above any WTP), so they only occur when the diffusion cap makes the
# target physically unreachable - the violation size then measures the shortfall.
COMFORT_FLOOR = float(os.environ['COMFORT_FLOOR']) if os.environ.get('COMFORT_FLOOR') else None
COMFORT_FLOOR_YEAR = int(os.environ.get('COMFORT_FLOOR_YEAR', '2040'))


def add_constraints(m):
    """Add all constraints to the model."""

    # 1. Suitability constraint
    def suitability_rule(m, t, a, s, y):
        return m.adopt_frac[t, a, s, y] <= m.suitable[t, a]
    m.suit_constr = Constraint(m.T, m.A, m.S, m.Y, rule=suitability_rule)

    # 2. Cumulative adoption = sum of all past adoptions
    def cumul_rule(m, t, a, s, y):
        return m.cumul_adopt[t, a, s, y] == sum(
            m.adopt_frac[t, a, s, y_past]
            for y_past in m.Y if y_past <= y
        )
    m.cumul_constr = Constraint(m.T, m.A, m.S, m.Y, rule=cumul_rule)

    # 3. Active adoption = sum of adoptions within lifetime + initial stock
    def active_rule(m, t, a, s, y):
        lifetime = value(m.lifetime[t])
        # Sum of new adoptions still within lifetime
        new_adoptions = sum(
            m.adopt_frac[t, a, s, y_past]
            for y_past in m.Y
            if y_past <= y and (y - y_past) < lifetime
        )
        # Add initial stock (adjusted for staggered expiry)
        initial = value(m.initial_active[t, a, s]) * value(m.initial_remaining[y])
        return m.active_frac[t, a, s, y] == new_adoptions + initial
    m.active_constr = Constraint(m.T, m.A, m.S, m.Y, rule=active_rule)

    # 4. Total active adoption <= 100%
    def total_adopt_rule(m, a, s, y):
        return sum(m.active_frac[t, a, s, y] for t in m.T) <= 1.0
    m.total_adopt = Constraint(m.A, m.S, m.Y, rule=total_adopt_rule)

    # 5. Diffusion limit: caps the GROWTH of the cooled share per period (first-time
    # adoption), not gross purchases. Replacement purchases keep the active share
    # constant and pass through freely - the cap is fitted to the observed NET
    # ownership growth (Mikrozensus 2012-2024), which occurred while the market was
    # also serving all replacement demand.
    def diffusion_rule(m, a, s, y):
        years_sorted = sorted(m.Y)
        active_now = sum(m.active_frac[t, a, s, y] for t in m.T)
        if y == years_sorted[0]:
            prev = sum(value(m.initial_active[t, a, s]) for t in m.T)
        else:
            y_prev = years_sorted[years_sorted.index(y) - 1]
            prev = sum(m.active_frac[t, a, s, y_prev] for t in m.T)
        return active_now - prev <= m.max_new_adopt[a, y]
    m.diffusion = Constraint(m.A, m.S, m.Y, rule=diffusion_rule)

    # 6. Like-for-like replacement (technology inertia, emerges from cost)
    # `continuing` cannot exceed what the cell had last period, nor what it has now.
    # Because continuing units pay only REPLACEMENT_FIXED_SHARE of the installation
    # cost, the optimizer pushes it to its upper bound wherever keeping the existing
    # technology is sensible - and switches anyway when the alternative is clearly
    # better, paying the full installation.
    def continuing_prev_rule(m, t, a, s, y):
        years_sorted = sorted(m.Y)
        if y == years_sorted[0]:
            return m.continuing[t, a, s, y] <= value(m.initial_active[t, a, s])
        y_prev = years_sorted[years_sorted.index(y) - 1]
        return m.continuing[t, a, s, y] <= m.active_frac[t, a, s, y_prev]
    m.continuing_prev = Constraint(m.T, m.A, m.S, m.Y, rule=continuing_prev_rule)

    def continuing_now_rule(m, t, a, s, y):
        # Bounded by the NON-SUNK active fraction: the initial stock carries no
        # investment charge at all, so it must not also claim a replacement discount
        # (that would make `first` negative and pay the model to do nothing).
        sunk = value(m.initial_active[t, a, s]) * value(m.initial_remaining[y])
        return m.continuing[t, a, s, y] <= m.active_frac[t, a, s, y] - sunk
    m.continuing_now = Constraint(m.T, m.A, m.S, m.Y, rule=continuing_now_rule)

    # 6. Comfort floor (equity target, optional - see header)
    if COMFORT_FLOOR is not None:
        res_ids = [a for a in m.A if ARCHETYPES[a].get('is_residential', True)]
        floor_years = [y for y in m.Y if y >= COMFORT_FLOOR_YEAR]
        m.comfort_violation = Var(res_ids, m.S, floor_years, domain=NonNegativeReals)

        def comfort_floor_rule(m, a, s, y):
            residual_share = 1 - sum(m.active_frac[t, a, s, y] for t in m.T)
            kh = residual_share * value(m.overheating_kh_no_cooling[a, y])
            for t in m.T:
                c = TECHNOLOGIES[t]['capacity_level']
                if c > 0:
                    kh += m.active_frac[t, a, s, y] * value(m.kh_unmet[a, c, y])
                else:
                    kh += m.active_frac[t, a, s, y] * value(m.overheating_kh_no_cooling[a, y])
            return kh <= COMFORT_FLOOR + m.comfort_violation[a, s, y]
        m.comfort_floor = Constraint(res_ids, m.S, floor_years, rule=comfort_floor_rule)

    # Note: Cooling balance constraint removed - hours_unmet now comes directly from 5RC
