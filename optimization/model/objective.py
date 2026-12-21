"""Objective function for the optimization model."""

import os
from pyomo.environ import Objective, minimize, value
from data import TECHNOLOGIES, ARCHETYPES, get_cop

# Global scale on all discomfort penalty rates. Default 0.1 (locked 2026-09-10):
# puts the mid-income rate at ~0.10 EUR/Kh, the upper end of the WTP range implied
# by stated-preference comfort surveys and AC-cost revealed preference (see
# PENALTY_CALIBRATION.md). Env var kept for sensitivity runs only.
PENALTY_SCALE = float(os.environ.get('PENALTY_SCALE', '0.1'))
COMFORT_FLOOR_VIOLATION_EUR = float(os.environ.get('COMFORT_FLOOR_VIOLATION_EUR', '10.0'))  # EUR/Kh

# Share of the fixed installation cost still incurred when a technology is REPLACED
# by the same technology. A replacement reuses the wall penetration, refrigerant
# lines and cabling, so only the unit swap and a short visit remain. ASSUMPTION
# (no source): most of the fixed cost is the installer visit, which is paid again;
# only the wall penetration and pipework are reused. Sensitivity parameter.
REPLACEMENT_FIXED_SHARE = float(os.environ.get('REPLACEMENT_FIXED_SHARE', '0.5'))


def capital_recovery_factor(r, n):
    """
    Calculate Capital Recovery Factor (CRF) for annualizing investment costs.

    CRF = r(1+r)^n / ((1+r)^n - 1)
    """
    if r == 0:
        return 1.0 / n
    return r * (1 + r)**n / ((1 + r)**n - 1)


def get_time_varying_discount_rate(base_rate, segment, year):
    """
    Get time-varying discount rate for income segments.
    As climate adaptation becomes mainstream, low/mid income become more forward-looking.

    Low:  15% (2025) → 3% (2080)
    Mid:  7% (2025) → 3% (2050), then stays at 3%
    High: 3% (constant)
    """
    if segment == 'low':
        # Linear decrease: 15% → 3% by 2080
        if year <= 2025:
            return 0.15
        elif year <= 2080:
            progress = (year - 2025) / (2080 - 2025)
            return 0.15 - progress * (0.15 - 0.03)
        else:
            return 0.03

    elif segment == 'mid':
        # Linear decrease: 7% → 3% by 2050
        if year <= 2025:
            return 0.07
        elif year <= 2050:
            progress = (year - 2025) / (2050 - 2025)
            return 0.07 - progress * (0.07 - 0.03)
        else:
            return 0.03

    else:  # high
        return 0.03


def get_kh_unmet_for_capacity(m, a, cap_level, y):
    """Get unmet discomfort (degree-hours above 26 C) for an archetype, capacity level, year.

    Kh weights every hot hour by how far the room is above the comfort limit, so severe
    heat counts more than marginal exceedance. No-cooling Kh is measured directly by the
    5RC; capacity-limited Kh is unmet hours x the archetype's mean exceedance.
    """
    if cap_level <= 0:
        return value(m.overheating_kh_no_cooling[a, y])
    if cap_level >= 1.0:
        return value(m.kh_unmet[a, 1.00, y])
    # Linear interpolation between tabulated levels: capacity derating (single-duct
    # portables) produces intermediate levels such as 0.65 that are not in the table.
    grid = [0.0, 0.25, 0.50, 0.75, 1.00]
    lo = max(g for g in grid if g <= cap_level)
    hi = min(g for g in grid if g >= cap_level)
    kh_lo = (value(m.overheating_kh_no_cooling[a, y]) if lo == 0
             else value(m.kh_unmet[a, lo, y]))
    if hi == lo:
        return kh_lo
    kh_hi = value(m.kh_unmet[a, hi, y])
    return kh_lo + (cap_level - lo) / (hi - lo) * (kh_hi - kh_lo)


# Willingness-to-pay for comfort proportional to household income (normal-good
# assumption; affordability differences are carried by the segment discount rates).
# Representative incomes straight from the published Statistik Austria EU-SILC 2025
# net household income distribution (P10 / median / P90). Full derivation, sources
# and calibration: optimization/PENALTY_CALIBRATION.md
SEGMENT_INCOME = {'low': 18678.0, 'mid': 48303.0, 'high': 100744.0}  # EUR/yr
# WTP grows with real household income (long-run Austrian real income growth ~1.5%/yr)
INCOME_GROWTH = 1.015


def get_time_varying_penalty(base_penalty, segment, year, start_year=2025):
    """
    Discomfort penalty in EUR per DEGREE-HOUR (Kh) above 26 C.

    rate(segment, year) = 2.0 EUR/Kh x (income_segment / income_high)
                          x escalation(year) x PENALTY_SCALE

    giving segment ratios 1 : 2.59 : 5.39 (low : mid : high). The absolute level is
    PENALTY_SCALE, calibrated to observed Vienna AC ownership (10% in 2024).
    """
    BASE_RATE_HIGH = 2.0
    income_ratio = SEGMENT_INCOME.get(segment, SEGMENT_INCOME['mid']) / SEGMENT_INCOME['high']

    # escalation = compound real income growth since 2025 (WTP proportional to income)
    escalation = INCOME_GROWTH ** (min(year, 2080) - 2025) if year > 2025 else 1.0

    return BASE_RATE_HIGH * income_ratio * escalation * PENALTY_SCALE


def get_cooling_kwh_for_capacity(m, a, cap_level, y):
    """Get cooling energy delivered (kWh) for a given archetype, capacity level, and year."""
    if cap_level == 0:
        return 0
    elif cap_level == 0.25:
        return value(m.cooling_kwh[a, 0.25, y])
    elif cap_level == 0.50:
        return value(m.cooling_kwh[a, 0.50, y])
    elif cap_level == 0.75:
        return value(m.cooling_kwh[a, 0.75, y])
    else:  # 1.00
        return value(m.cooling_kwh[a, 1.00, y])


def add_objective(m, years):
    """Add objective function: minimize total annualized cost."""

    def cost_rule(m):
        total = 0
        base_year = years[0]

        for a in m.A:
            for s in m.S:
                n_bldg = m.stock[a] * m.seg_share[a, s]
                base_r = value(m.discount[s])

                for y in m.Y:
                    # Time-varying discount rate
                    r = get_time_varying_discount_rate(base_r, s, y)

                    # Discount factor
                    df = (1 + r) ** (-(y - base_year))

                    # Climate factor (increases cooling need over time)
                    cf = value(m.climate_factor[y])

                    # Years per period (model runs every 5 years)
                    years_per_period = 5

                    # Annualized investment + installation cost (charged every year equipment is active)
                    # Exclude initial stock (sunk cost - already paid for)
                    inv = 0
                    for t in m.T:
                        # Investment = size-independent installation + per-kW equipment.
                        # Dwelling-scale technologies are installed once per dwelling,
                        # so their fixed cost is incurred that many times per building.
                        n_units = (ARCHETYPES[a].get('dwellings_per_building', 1.0)
                                   if TECHNOLOGIES[t].get('per_dwelling', False) else 1.0)
                        # Initial stock has no investment cost (sunk)
                        initial = value(m.initial_active[t, a, s]) * value(m.initial_remaining[y])
                        new_active = m.active_frac[t, a, s, y] - initial
                        # Equipment always costs full price; the fixed installation is
                        # only fully paid on a FIRST install. Like-for-like replacement
                        # reuses the pipework, wall penetration and cabling, so it pays
                        # only REPLACEMENT_FIXED_SHARE of it (see constraints.py).
                        equip = m.cap_level[t] * m.peak_kW[a, y] * \
                                (m.inv_cost[t, y] + m.install_cost[t, y])
                        fixed = value(m.install_fixed[t]) * n_units
                        cont = m.continuing[t, a, s, y]
                        first = new_active - cont
                        crf = capital_recovery_factor(r, TECHNOLOGIES[t]['lifetime'])
                        inv += (new_active * equip
                                + first * fixed
                                + cont * fixed * REPLACEMENT_FIXED_SHARE) * crf * years_per_period

                    # Maintenance cost (charged every year equipment is active)
                    maint = sum(
                        m.active_frac[t, a, s, y] * m.cap_level[t] * m.peak_kW[a, y] * m.maint[t]
                        * years_per_period
                        for t in m.T
                    )

                    # Operating cost (electricity) - charged every year equipment is active
                    op = 0
                    for t in m.T:
                        cap_level = TECHNOLOGIES[t]['capacity_level']
                        if TECHNOLOGIES[t]['cop_2025'] > 0 and cap_level > 0:
                            cop = get_cop(t, y)
                            cooling_kwh = get_cooling_kwh_for_capacity(m, a, cap_level, y)
                            # a single-duct portable produces more gross cooling than
                            # it delivers: the exhaust pulls warm outside air back in
                            eff = TECHNOLOGIES[t].get('effective_factor', 1.0)
                            elec_kwh = (cooling_kwh / eff) * cf / cop
                            op += m.active_frac[t, a, s, y] * elec_kwh * m.elec_price * years_per_period

                    # Penalty for unmet cooling hours (charged every year)
                    # Non-residential: penalty scaled by floor area (productivity loss)
                    # Residential: use segment-based penalty (time-varying for low income)
                    if ARCHETYPES[a].get('is_residential', True):
                        base_penalty = value(m.penalty[s])
                        # EUR/Kh per HOUSEHOLD. The 5RC reports degree-hours for one
                        # representative zone per building, but every dwelling in that
                        # building suffers them, while the equipment cost scales with
                        # the building's kW. Counting discomfort once per building
                        # therefore penalised multi-dwelling buildings by a factor of
                        # their dwelling count (large MFH never adopted, at any price).
                        penalty_rate = (get_time_varying_penalty(base_penalty, s, y)
                                        * ARCHETYPES[a].get('dwellings_per_building', 1.0))
                    else:
                        floor_area = ARCHETYPES[a].get('floor_area_m2', 1000)
                        # EUR/Kh, rebased from the former per-hour rate (productivity loss)
                        penalty_rate = (4.0 + floor_area * 0.002) * PENALTY_SCALE

                    pen = 0
                    for t in m.T:
                        # Effective capacity: what the unit actually removes (a 100%
                        # portable delivers ~65%), so its residual discomfort matches
                        # a correspondingly smaller system
                        cap_level = (TECHNOLOGIES[t]['capacity_level']
                                     * TECHNOLOGIES[t].get('effective_factor', 1.0))
                        kh_unmet = get_kh_unmet_for_capacity(m, a, cap_level, y)
                        pen += m.active_frac[t, a, s, y] * kh_unmet * cf * penalty_rate * years_per_period

                    # Penalty for residual (fraction without any technology)
                    residual = 1 - sum(m.active_frac[t, a, s, y] for t in m.T)
                    kh_residual = value(m.overheating_kh_no_cooling[a, y])
                    pen += residual * kh_residual * cf * penalty_rate * years_per_period

                    # Comfort-floor violations (equity target, soft): charged per
                    # household at a price far above any WTP so they occur only when
                    # the target is physically unreachable (diffusion cap).
                    if hasattr(m, 'comfort_violation') and (a, s, y) in m.comfort_violation:
                        pen += (m.comfort_violation[a, s, y] * COMFORT_FLOOR_VIOLATION_EUR
                                * ARCHETYPES[a].get('dwellings_per_building', 1.0)
                                * years_per_period)

                    total += df * n_bldg * (inv + maint + op + pen)

        return total

    m.cost = Objective(rule=cost_rule, sense=minimize)
