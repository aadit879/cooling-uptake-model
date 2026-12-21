"""Results reporting and export."""

import pandas as pd
import matplotlib.pyplot as plt
from pyomo.environ import value
from data import ARCHETYPES


def print_results(model, report_until=2050):
    """Print optimization results to console.

    Args:
        model: Solved Pyomo model
        report_until: Only show years up to this value (default 2050)
    """

    print("\n" + "="*80)
    print("OPTIMIZATION RESULTS")
    print("="*80)

    print(f"\nTotal System Cost (NPV): EUR {value(model.cost):,.0f}")

    # Filter years for reporting
    report_years = [y for y in sorted(model.Y) if y <= report_until]

    # Adoption by year
    print("\n--- ADOPTION RATE BY YEAR (% of segment) ---")
    header = f"{'Archetype':<15} {'Segment':<8} {'Tech':<12} "
    header += " ".join([f"{y}" for y in report_years])
    print(header)
    print("-"*80)

    for a in sorted(model.A):
        for s in model.S:
            for t in model.T:
                if t == 'no_cooling':
                    continue
                total = sum(value(model.adopt_frac[t, a, s, y]) for y in report_years)
                if total > 0.001:
                    row = f"{a:<15} {s:<8} {t:<12} "
                    for y in report_years:
                        frac = value(model.adopt_frac[t, a, s, y]) * 100
                        row += f"{frac:5.1f} "
                    print(row)

    # Active adoption by year (what's currently working)
    print("\n--- ACTIVE COOLING BY YEAR (% of segment) ---")
    header = f"{'Archetype':<15} {'Segment':<8} {'Tech':<12} "
    header += " ".join([f"{y}" for y in report_years])
    print(header)
    print("-"*80)

    for a in sorted(model.A):
        for s in model.S:
            for t in model.T:
                if t == 'no_cooling':
                    continue
                total = sum(value(model.active_frac[t, a, s, y]) for y in report_years)
                if total > 0.001:
                    row = f"{a:<15} {s:<8} {t:<12} "
                    for y in report_years:
                        frac = value(model.active_frac[t, a, s, y]) * 100
                        row += f"{frac:5.1f} "
                    print(row)

    # Cumulative by final year (of reporting period)
    last_year = report_until
    print(f"\n--- CUMULATIVE ADOPTION BY {last_year} ---")
    print(f"{'Archetype':<15} {'Segment':<8} {'Technology':<12} {'%':<8} {'Buildings':<10}")
    print("-"*60)

    for a in sorted(model.A):
        for s in model.S:
            for t in model.T:
                if t == 'no_cooling':
                    continue
                cumul = value(model.cumul_adopt[t, a, s, last_year])
                if cumul > 0.001:
                    n_bldg = value(model.stock[a]) * value(model.seg_share[a, s]) * cumul
                    print(f"{a:<15} {s:<8} {t:<12} {cumul*100:<8.1f} {n_bldg:<10.0f}")

    # Summary
    print("\n--- SUMMARY ---")
    total_buildings = sum(value(model.stock[a]) for a in model.A)

    adopted = 0
    for a in model.A:
        for s in model.S:
            for t in model.T:
                if t != 'no_cooling':
                    adopted += (
                        value(model.stock[a]) *
                        value(model.seg_share[a, s]) *
                        value(model.active_frac[t, a, s, last_year])
                    )

    print(f"Total buildings: {total_buildings:,.0f}")
    print(f"With cooling by {last_year}: {adopted:,.0f} ({adopted/total_buildings*100:.1f}%)")
    print(f"Without cooling: {total_buildings - adopted:,.0f} ({(1-adopted/total_buildings)*100:.1f}%)")


def save_results(model, filename='results.csv', report_until=2050):
    """Save detailed results to CSV.

    Args:
        model: Solved Pyomo model
        filename: Output CSV path
        report_until: Only include years up to this value (default 2050)
    """

    data = []
    for y in model.Y:
        if y > report_until:
            continue  # Skip years beyond reporting horizon
        for a in model.A:
            for s in model.S:
                for t in model.T:
                    adopt = value(model.adopt_frac[t, a, s, y])
                    cumul = value(model.cumul_adopt[t, a, s, y])
                    active = value(model.active_frac[t, a, s, y])

                    if adopt > 0.001 or active > 0.001:
                        arch_data = ARCHETYPES.get(a, {})
                        data.append({
                            'year': y,
                            'building_category': arch_data.get('building_category', a),
                            'construction_period_start': arch_data.get('construction_period_start', ''),
                            'construction_period_end': arch_data.get('construction_period_end', ''),
                            'segment': s,
                            'technology': t,
                            'new_adoption_pct': adopt * 100,
                            'cumulative_pct': cumul * 100,
                            'active_pct': active * 100,
                            'buildings': value(model.stock[a]) * value(model.seg_share[a, s]) * active
                        })

    if data:
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False)
        print(f"\nResults saved to {filename}")
    else:
        print("\nNo adoptions to save.")

    return data


def save_summary_table(model, filename='adoption_summary.csv', report_until=2050):
    """Save summary table: rows=archetypes, columns=years, values=total adoption %.

    Args:
        model: Solved Pyomo model
        filename: Output CSV path
        report_until: Only include years up to this value (default 2050)
    """

    report_years = [y for y in sorted(model.Y) if y <= report_until]

    data = []
    for a in sorted(model.A):
        arch_data = ARCHETYPES.get(a, {})
        row = {
            'building_category': arch_data.get('building_category', a),
            'construction_period_start': arch_data.get('construction_period_start', ''),
            'construction_period_end': arch_data.get('construction_period_end', ''),
        }
        for y in report_years:
            # Sum active_frac across all segments and real cooling technologies, weighted by segment share
            total_active = 0
            for s in model.S:
                seg_share = value(model.seg_share[a, s])
                for t in model.T:
                    if t == 'no_cooling':
                        continue
                    active = value(model.active_frac[t, a, s, y])
                    total_active += seg_share * active
            row[str(y)] = round(total_active * 100, 2)
        data.append(row)

    df = pd.DataFrame(data)
    df.to_csv(filename, index=False)
    print(f"Summary table saved to {filename}")

    return df


def save_summary_aggregated(model, filename='adoption_summary_aggregated.csv', report_until=2050):
    """Save aggregated summary: 20 rows (one per building_category), weighted avg by building stock.

    Args:
        model: Solved Pyomo model
        filename: Output CSV path
        report_until: Only include years up to this value (default 2050)
    """

    report_years = [y for y in sorted(model.Y) if y <= report_until]
    year_cols = [str(y) for y in report_years]

    # Build data with stock for weighting
    data = []
    for a in sorted(model.A):
        arch_data = ARCHETYPES.get(a, {})
        stock = arch_data.get('stock', 0)

        row = {
            'building_category': arch_data.get('building_category', a),
            'stock': stock,
        }

        for y in report_years:
            total_active = 0
            for s in model.S:
                seg_share = value(model.seg_share[a, s])
                for t in model.T:
                    if t == 'no_cooling':
                        continue
                    active = value(model.active_frac[t, a, s, y])
                    total_active += seg_share * active
            row[str(y)] = total_active * 100

        data.append(row)

    df = pd.DataFrame(data)

    # Group by building_category and calculate weighted average
    def weighted_avg(group):
        result = {}
        weights = group['stock']
        total_weight = weights.sum()
        if total_weight > 0:
            for col in year_cols:
                result[col] = round((group[col] * weights).sum() / total_weight, 2)
        else:
            for col in year_cols:
                result[col] = 0.0
        result['total_stock'] = total_weight
        return pd.Series(result)

    df_agg = df.groupby('building_category').apply(weighted_avg).reset_index()

    # Reorder columns
    cols = ['building_category', 'total_stock'] + year_cols
    df_agg = df_agg[cols]

    df_agg.to_csv(filename, index=False)
    print(f"Aggregated summary saved to {filename}")

    return df_agg


def save_cost_breakdown(model, filename='cost_breakdown.csv', report_until=2100):
    """Decompose the objective into its four cost components, per year.

    The objective function sums investment, maintenance, electricity and discomfort
    penalty into a single number. This re-walks the same loops after solving and keeps
    the components separate, so the cost structure can be reported and compared across
    runs (e.g. cost-optimal vs diffusion-constrained).

    All values are discounted EUR (NPV), consistent with model.cost. The 'total' column
    summed over all years reproduces value(model.cost) - a mismatch means this function
    has drifted from objective.py.
    """
    from data import TECHNOLOGIES, get_cop
    from model.objective import (
        capital_recovery_factor,
        get_time_varying_discount_rate,
        get_time_varying_penalty,
        get_kh_unmet_for_capacity,
        get_cooling_kwh_for_capacity,
        PENALTY_SCALE,
    )

    years = [y for y in sorted(model.Y) if y <= report_until]
    base_year = min(model.Y)
    years_per_period = 5

    rows = []
    for y in years:
        investment = maintenance = electricity = penalty_cost = 0.0
        # Physical, UNDISCOUNTED quantities: what is actually consumed / endured in
        # this period. Use these for energy and comfort figures; the *_eur columns are
        # discounted present values and are only meaningful for cost comparisons.
        elec_kwh_phys = unmet_kh_phys = 0.0
        # Real-money (undiscounted) cost components: what is actually spent in the
        # period, in constant 2025 prices - for cost-over-time figures.
        inv_real = maint_real = elec_real = pen_real = 0.0
        # Residential-only mirrors. The study's scope is residential; totals that mix
        # in non-residential (whose Vienna counts are a uniform proxy) are not quotable
        # as city figures. Columns suffixed _res carry residential only.
        inv_res = maint_res = elec_res = pen_res = 0.0
        elec_kwh_res = unmet_kh_res = 0.0
        cf = value(model.climate_factor[y])

        for a in model.A:
            is_res = ARCHETYPES[a].get('is_residential', True)
            peak = value(model.peak_kW[a, y])

            for s in model.S:
                n_bldg = value(model.stock[a]) * value(model.seg_share[a, s])
                if n_bldg == 0:
                    continue

                r = get_time_varying_discount_rate(value(model.discount[s]), s, y)
                df = (1 + r) ** (-(y - base_year))
                w = df * n_bldg

                if is_res:
                    # EUR/Kh per household (see objective.py: every dwelling in the
                    # building suffers the same degree-hours)
                    penalty_rate = (get_time_varying_penalty(value(model.penalty[s]), s, y)
                                    * ARCHETYPES[a].get('dwellings_per_building', 1.0))
                else:
                    penalty_rate = (4.0 + ARCHETYPES[a].get('floor_area_m2', 1000) * 0.002) * PENALTY_SCALE

                for t in model.T:
                    active = value(model.active_frac[t, a, s, y])
                    cap_level = TECHNOLOGIES[t]['capacity_level']

                    # Investment: initial stock is sunk, so only newly adopted capacity pays
                    initial = value(model.initial_active[t, a, s]) * value(model.initial_remaining[y])
                    new_active = active - initial
                    inv_annuity = new_active * value(model.cap_level[t]) * peak * (
                        value(model.inv_cost[t, y]) + value(model.install_cost[t, y])
                    ) * capital_recovery_factor(r, TECHNOLOGIES[t]['lifetime']) * years_per_period
                    investment += w * inv_annuity
                    inv_real += n_bldg * inv_annuity
                    if is_res:
                        inv_res += n_bldg * inv_annuity

                    maint_this = active * value(model.cap_level[t]) * peak * \
                        value(model.maint[t]) * years_per_period
                    maintenance += w * maint_this
                    maint_real += n_bldg * maint_this
                    if is_res:
                        maint_res += n_bldg * maint_this

                    if TECHNOLOGIES[t]['cop_2025'] > 0 and cap_level > 0:
                        kwh = get_cooling_kwh_for_capacity(model, a, cap_level, y)
                        electricity += w * active * (kwh * cf / get_cop(t, y)) * \
                            value(model.elec_price) * years_per_period
                        elec_kwh_phys += n_bldg * active * (kwh * cf / get_cop(t, y)) * \
                            years_per_period
                        elec_real += n_bldg * active * (kwh * cf / get_cop(t, y)) * \
                            value(model.elec_price) * years_per_period

                    kh_unmet = get_kh_unmet_for_capacity(model, a, cap_level, y)
                    penalty_cost += w * active * kh_unmet * cf * penalty_rate * years_per_period
                    unmet_kh_phys += n_bldg * active * kh_unmet * cf * years_per_period * \
                        ARCHETYPES[a].get('dwellings_per_building', 1.0)
                    pen_real += n_bldg * active * kh_unmet * cf * penalty_rate * years_per_period
                    if is_res:
                        pen_res += n_bldg * active * kh_unmet * cf * penalty_rate * years_per_period
                        unmet_kh_res += n_bldg * active * kh_unmet * cf * years_per_period *                             ARCHETYPES[a].get('dwellings_per_building', 1.0)

                # Buildings assigned no technology at all still suffer the discomfort
                residual = 1 - sum(value(model.active_frac[t, a, s, y]) for t in model.T)
                penalty_cost += w * residual * value(model.overheating_kh_no_cooling[a, y]) * \
                    cf * penalty_rate * years_per_period
                unmet_kh_phys += n_bldg * residual * value(model.overheating_kh_no_cooling[a, y]) * \
                    cf * years_per_period * ARCHETYPES[a].get('dwellings_per_building', 1.0)
                pen_real += n_bldg * residual * value(model.overheating_kh_no_cooling[a, y]) * \
                    cf * penalty_rate * years_per_period

        rows.append({
            'year': y,
            'investment_eur': round(investment, 0),
            'maintenance_eur': round(maintenance, 0),
            'electricity_eur': round(electricity, 0),
            'discomfort_penalty_eur': round(penalty_cost, 0),
            'total_eur': round(investment + maintenance + electricity + penalty_cost, 0),
            # physical, undiscounted - use these for energy / comfort figures
            'electricity_kwh': round(elec_kwh_phys, 0),
            'unmet_kh_households': round(unmet_kh_phys, 0),
            # real money (undiscounted, constant 2025 prices) - for cost-over-time figures
            'investment_eur_real': round(inv_real, 0),
            'maintenance_eur_real': round(maint_real, 0),
            'electricity_eur_real': round(elec_real, 0),
            'discomfort_penalty_eur_real': round(pen_real, 0),
            'total_eur_real': round(inv_real + maint_real + elec_real + pen_real, 0),
            # RESIDENTIAL ONLY (study scope): real money + physical units
            'investment_eur_res': round(inv_res, 0),
            'maintenance_eur_res': round(maint_res, 0),
            'electricity_eur_res': round(elec_res, 0),
            'discomfort_penalty_eur_res': round(pen_res, 0),
            'total_eur_res': round(inv_res + maint_res + elec_res + pen_res, 0),
            'electricity_kwh_res': round(elec_kwh_res, 0),
            'unmet_kh_households_res': round(unmet_kh_res, 0),
        })

    df = pd.DataFrame(rows)

    # Whole-horizon totals, plus shares - the row usually quoted in a paper
    totals = {
        'year': 'TOTAL',
        'investment_eur': df['investment_eur'].sum(),
        'maintenance_eur': df['maintenance_eur'].sum(),
        'electricity_eur': df['electricity_eur'].sum(),
        'discomfort_penalty_eur': df['discomfort_penalty_eur'].sum(),
        'total_eur': df['total_eur'].sum(),
        'electricity_kwh': df['electricity_kwh'].sum(),
        'unmet_kh_households': df['unmet_kh_households'].sum(),
        'investment_eur_real': df['investment_eur_real'].sum(),
        'maintenance_eur_real': df['maintenance_eur_real'].sum(),
        'electricity_eur_real': df['electricity_eur_real'].sum(),
        'discomfort_penalty_eur_real': df['discomfort_penalty_eur_real'].sum(),
        'total_eur_real': df['total_eur_real'].sum(),
        'investment_eur_res': df['investment_eur_res'].sum(),
        'maintenance_eur_res': df['maintenance_eur_res'].sum(),
        'electricity_eur_res': df['electricity_eur_res'].sum(),
        'discomfort_penalty_eur_res': df['discomfort_penalty_eur_res'].sum(),
        'total_eur_res': df['total_eur_res'].sum(),
        'electricity_kwh_res': df['electricity_kwh_res'].sum(),
        'unmet_kh_households_res': df['unmet_kh_households_res'].sum(),
    }
    df = pd.concat([df, pd.DataFrame([totals])], ignore_index=True)
    df.to_csv(filename, index=False)

    grand = totals['total_eur']
    print(f"\nCost breakdown saved to {filename}")
    print(f"{'Component':<24}{'NPV (EUR)':>18}{'share':>9}")
    print('-' * 51)
    for label, key in [('Investment', 'investment_eur'),
                       ('Maintenance', 'maintenance_eur'),
                       ('Electricity', 'electricity_eur'),
                       ('Discomfort penalty', 'discomfort_penalty_eur')]:
        v = totals[key]
        print(f"{label:<24}{v:>18,.0f}{100*v/grand if grand else 0:>8.1f}%")
    print('-' * 51)
    print(f"{'TOTAL':<24}{grand:>18,.0f}")

    # Consistency check against the solved objective
    if report_until >= max(model.Y):
        obj = value(model.cost)
        drift = abs(grand - obj) / obj if obj else 0
        status = 'OK' if drift < 0.01 else 'MISMATCH - check objective.py'
        print(f"Objective value: {obj:,.0f}   deviation: {100*drift:.2f}%  [{status}]")

    return df




# Comfort-poverty threshold: a household above this many degree-hours above 26 C per
# year is counted as inadequately cooled. Anchored to the comfort level households
# experienced in 2010 (~1,250 Kh, simulation hindcast) - the equity target uses the
# same level, so the two are read on one scale.
COMFORT_POVERTY_KH = 1200.0


def save_scenario_summary(model, filename='scenario_summary.csv', years_per_period=5):
    """Headline indicators per year - the single file every scenario comparison uses.

    Residential only (the study's scope). Adoption is reported DWELLING-weighted
    (what the Mikrozensus measures and what the ABM simulation reports); the
    building-weighted value is kept for reference. Comfort is measured in degree-hours
    above 26 C per household per year (Kh/hh/yr) - severity-weighted, comparable
    across building types and scenarios.
    """
    from data import TECHNOLOGIES
    from model.objective import (get_time_varying_discount_rate, capital_recovery_factor,
                                 get_cooling_kwh_for_capacity, get_kh_unmet_for_capacity)
    from data import get_cop

    res_ids = [a for a in model.A if ARCHETYPES[a].get('is_residential', True)]
    rows = []
    for y in sorted(model.Y):
        cf = value(model.climate_factor[y])
        dw_tot = dw_cooled = 0.0
        bl_tot = bl_cooled = 0.0
        kh_tot = 0.0
        dw_above = 0.0
        elec_kwh = cost_real = 0.0
        seg = {sg: {'dw': 0.0, 'cooled': 0.0, 'kh': 0.0} for sg in model.S}

        for a in res_ids:
            dpb = ARCHETYPES[a].get('dwellings_per_building', 1.0)
            peak = value(model.peak_kW[a, y])
            for sname in model.S:
                n_bldg = value(model.stock[a]) * value(model.seg_share[a, sname])
                if n_bldg == 0:
                    continue
                n_dw = n_bldg * dpb
                r = get_time_varying_discount_rate(value(model.discount[sname]), sname, y)

                active_sum = 0.0
                kh_cell = 0.0
                above_frac = 0.0          # share of THIS cell's households above the threshold
                for t in model.T:
                    frac = value(model.active_frac[t, a, sname, y])
                    c = TECHNOLOGIES[t]['capacity_level']
                    active_sum += frac if t != 'no_cooling' else 0.0
                    kh_t = (get_kh_unmet_for_capacity(model, a, c, y) if c > 0
                            else value(model.overheating_kh_no_cooling[a, y]))
                    kh_cell += frac * kh_t
                    # count per technology, not on the cell average: a cell that is
                    # mostly cooled must not push its cooled households over the line
                    if kh_t * cf > COMFORT_POVERTY_KH:
                        above_frac += frac
                    if c > 0 and TECHNOLOGIES[t]['cop_2025'] > 0:
                        kwh = get_cooling_kwh_for_capacity(model, a, c, y)
                        elec_kwh += n_bldg * frac * kwh * cf / get_cop(t, y)
                        cost_real += n_bldg * frac * (kwh * cf / get_cop(t, y)) * value(model.elec_price)
                    initial = value(model.initial_active[t, a, sname]) * value(model.initial_remaining[y])
                    new_active = value(model.active_frac[t, a, sname, y]) - initial
                    cost_real += n_bldg * new_active * c * peak * (
                        value(model.inv_cost[t, y]) + value(model.install_cost[t, y])
                    ) * capital_recovery_factor(r, TECHNOLOGIES[t]['lifetime'])
                    cost_real += n_bldg * value(model.active_frac[t, a, sname, y]) * c * peak * value(model.maint[t])

                residual_share = 1 - sum(value(model.active_frac[t, a, sname, y]) for t in model.T)
                kh_no_cool = value(model.overheating_kh_no_cooling[a, y])
                kh_cell += residual_share * kh_no_cool
                kh_cell *= cf                      # degree-hours per household per YEAR
                if kh_no_cool * cf > COMFORT_POVERTY_KH:
                    above_frac += residual_share

                dw_tot += n_dw
                dw_cooled += n_dw * active_sum
                bl_tot += n_bldg
                bl_cooled += n_bldg * active_sum
                kh_tot += n_dw * kh_cell
                dw_above += n_dw * min(above_frac, 1.0)
                seg[sname]['dw'] += n_dw
                seg[sname]['cooled'] += n_dw * active_sum
                seg[sname]['kh'] += n_dw * kh_cell

        row = {
            'year': y,
            'adoption_pct_dwellings': round(100 * dw_cooled / dw_tot, 2) if dw_tot else 0.0,
            'adoption_pct_buildings': round(100 * bl_cooled / bl_tot, 2) if bl_tot else 0.0,
            'residual_kh_per_household': round(kh_tot / dw_tot, 1) if dw_tot else 0.0,
            f'households_above_{int(COMFORT_POVERTY_KH)}kh_pct': round(100 * dw_above / dw_tot, 2) if dw_tot else 0.0,
            'electricity_twh': round(elec_kwh / 1e9, 4),
            'electricity_kwh_per_dwelling': round(elec_kwh / dw_tot, 1) if dw_tot else 0.0,
            'cost_eur_per_dwelling_yr': round(cost_real / dw_tot, 1) if dw_tot else 0.0,
            'total_cost_meur_real_yr': round(cost_real / 1e6, 1),
            'dwellings_total': round(dw_tot, 0),
        }
        for sname in model.S:
            d = seg[sname]
            row[f'adoption_pct_{sname}'] = round(100 * d['cooled'] / d['dw'], 2) if d['dw'] else 0.0
            row[f'residual_kh_{sname}'] = round(d['kh'] / d['dw'], 1) if d['dw'] else 0.0
        rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(filename, index=False)
    mid = df[df.year == 2050]
    if len(mid):
        m = mid.iloc[0]
        print(f"Scenario summary -> {filename}")
        print(f"  2050: {m.adoption_pct_dwellings:.1f}% of dwellings cooled | "
              f"{m.residual_kh_per_household:.0f} Kh/household/yr | "
              f"{m[f'households_above_{int(COMFORT_POVERTY_KH)}kh_pct']:.1f}% above {COMFORT_POVERTY_KH:.0f} Kh | "
              f"{m.electricity_twh:.2f} TWh/yr")
    return df

def save_comfort_target(model, filename='comfort_target.csv'):
    """Per-year diagnostic for the comfort-floor (equity target) scenarios.

    Answers "is the target actually met?" - which the cost columns cannot. For each
    year from the target year on, reports the residual discomfort per household in the
    worst-off cell, the share of households still above the floor, and the total
    shortfall. Written only when a comfort floor is active.
    """
    from model.constraints import COMFORT_FLOOR, COMFORT_FLOOR_YEAR
    from data import TECHNOLOGIES

    if COMFORT_FLOOR is None:
        return None

    rows = []
    for y in sorted(model.Y):
        if y < COMFORT_FLOOR_YEAR:
            continue
        worst = 0.0
        hh_total = hh_above = 0.0
        violation_kh = 0.0
        for a in model.A:
            if not ARCHETYPES[a].get('is_residential', True):
                continue
            dw = ARCHETYPES[a].get('dwellings_per_building', 1.0)
            for s in model.S:
                n_hh = value(model.stock[a]) * value(model.seg_share[a, s]) * dw
                if n_hh == 0:
                    continue
                # residual degree-hours per household in this cell
                residual_share = 1 - sum(value(model.active_frac[t, a, s, y]) for t in model.T)
                kh = residual_share * value(model.overheating_kh_no_cooling[a, y])
                for t in model.T:
                    c = TECHNOLOGIES[t]['capacity_level']
                    frac = value(model.active_frac[t, a, s, y])
                    kh += frac * (value(model.kh_unmet[a, c, y]) if c > 0
                                  else value(model.overheating_kh_no_cooling[a, y]))
                kh *= value(model.climate_factor[y])
                worst = max(worst, kh)
                hh_total += n_hh
                if kh > COMFORT_FLOOR + 1e-6:
                    hh_above += n_hh
                    violation_kh += (kh - COMFORT_FLOOR) * n_hh
        rows.append({
            'year': y,
            'comfort_floor_kh': COMFORT_FLOOR,
            'max_residual_kh_per_household': round(worst, 1),
            'households_above_floor_pct': round(100 * hh_above / hh_total, 2) if hh_total else 0.0,
            'total_violation_kh': round(violation_kh, 0),
            'target_met': bool(hh_above == 0),
        })

    df = pd.DataFrame(rows)
    df.to_csv(filename, index=False)
    met = df['target_met'].tolist()
    first = df.loc[df['target_met'], 'year']
    print(f"Comfort target ({COMFORT_FLOOR:.0f} Kh from {COMFORT_FLOOR_YEAR}): "
          + (f"first met in {int(first.iloc[0])}" if len(first) else "NEVER met within the horizon")
          + f" -> {filename}")
    return df

def save_technology_demand(model, filename='technology_demand.csv', report_until=2050):
    """Save aggregate new installations per year by technology.

    Shows total market demand - how many new units are needed each year.

    Args:
        model: Solved Pyomo model
        filename: Output CSV path
        report_until: Only include years up to this value (default 2050)
    """

    report_years = [y for y in sorted(model.Y) if y <= report_until]

    # Get base technology names (without capacity suffix)
    def get_base_tech(t):
        if t == 'no_cooling':
            return 'no_cooling'
        parts = t.rsplit('_', 1)
        if len(parts) == 2 and parts[1].isdigit():
            return parts[0]
        return t

    # Aggregate by base technology
    base_techs = sorted(set(get_base_tech(t) for t in model.T if t != 'no_cooling'))

    data = []
    for y in report_years:
        row = {'year': y}
        total = 0

        for base in base_techs:
            # Sum new installations across all archetypes, segments, and capacity levels
            units = 0
            for t in model.T:
                if get_base_tech(t) == base:
                    for a in model.A:
                        for s in model.S:
                            adopt = value(model.adopt_frac[t, a, s, y])
                            stock = value(model.stock[a])
                            seg_share = value(model.seg_share[a, s])
                            units += adopt * stock * seg_share
            row[base] = int(round(units))
            total += units

        row['total'] = int(round(total))
        data.append(row)

    df = pd.DataFrame(data)

    # Reorder columns
    cols = ['year'] + base_techs + ['total']
    df = df[cols]

    df.to_csv(filename, index=False)
    print(f"Technology demand saved to {filename}")

    return df


def plot_results_from_csv(csv_path, report_until=2050, output_dir='output'):
    """Plot adoption results as individual figures."""
    import os

    df = pd.read_csv(csv_path)

    # Filter to reporting years
    df = df[df['year'] <= report_until]
    years = sorted(df['year'].unique())
    archetypes = sorted(df['archetype'].unique())
    segments = sorted(df['segment'].unique())

    # Get base technology names (without capacity suffix)
    df['base_tech'] = df['technology'].apply(lambda x: x.rsplit('_', 1)[0] if x != 'no_cooling' else x)
    base_techs = [t for t in df['base_tech'].unique() if t != 'no_cooling']

    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)

    # --- Figure 1: Active cooling by archetype ---
    plt.figure(figsize=(10, 6))
    for a in archetypes:
        total_active = []
        for y in years:
            mask = (df['year'] == y) & (df['archetype'] == a)
            active = df[mask].groupby('segment')['active_pct'].sum().mean()
            total_active.append(active if not pd.isna(active) else 0)
        plt.plot(years, total_active, marker='o', linewidth=2, label=a)

    plt.xlabel('Year', fontsize=12)
    plt.ylabel('Buildings with active cooling (%)', fontsize=12)
    plt.title('Active Cooling by Archetype', fontsize=14, fontweight='bold')
    plt.legend(loc='best')
    plt.grid(True, alpha=0.3)
    plt.ylim(0, 100)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'active_by_archetype.png'), dpi=150)
    plt.show()

    # --- Figure 2: Technology mix (all buildings) ---
    plt.figure(figsize=(10, 6))

    tech_totals = {base: [] for base in base_techs}
    for y in years:
        for base in base_techs:
            mask = (df['year'] == y) & (df['base_tech'] == base)
            total = df[mask]['buildings'].sum()
            tech_totals[base].append(total)

    tech_colors = {
        'portable_ac': '#66c2a5',
        'split_ac': '#fc8d62',
        'central_ac': '#8da0cb',
        'heat_pump': '#e78ac3'
    }

    bottom = [0] * len(years)
    for base in base_techs:
        if sum(tech_totals[base]) > 0:
            color = tech_colors.get(base, '#999999')
            plt.bar(years, tech_totals[base], bottom=bottom, label=base, color=color, width=3)
            bottom = [b + t for b, t in zip(bottom, tech_totals[base])]

    plt.xlabel('Year', fontsize=12)
    plt.ylabel('Number of buildings', fontsize=12)
    plt.title('Technology Mix Over Time', fontsize=14, fontweight='bold')
    plt.legend(loc='upper left')
    plt.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'technology_mix.png'), dpi=150)
    plt.show()

    # --- Figure 3: Adoption by income segment ---
    plt.figure(figsize=(10, 6))

    width = 0.25
    x = range(len(years))

    for i, s in enumerate(segments):
        seg_active = []
        for y in years:
            mask = (df['year'] == y) & (df['segment'] == s)
            active = df[mask]['active_pct'].sum() / len(archetypes)
            seg_active.append(active if not pd.isna(active) else 0)
        plt.bar([xi + i * width for xi in x], seg_active, width, label=s)

    plt.xlabel('Year', fontsize=12)
    plt.ylabel('Active cooling (%)', fontsize=12)
    plt.title('Adoption by Income Segment', fontsize=14, fontweight='bold')
    plt.xticks([xi + width for xi in x], years)
    plt.legend()
    plt.grid(True, alpha=0.3, axis='y')
    plt.ylim(0, 100)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'adoption_by_segment.png'), dpi=150)
    plt.show()

    # --- Figure 4: New vs Cumulative adoption ---
    plt.figure(figsize=(10, 6))

    new_adopt = []
    cumul_adopt = []

    for y in years:
        mask = df['year'] == y
        new = df[mask]['new_adoption_pct'].mean()
        cumul = df[mask]['cumulative_pct'].mean()
        new_adopt.append(new if not pd.isna(new) else 0)
        cumul_adopt.append(cumul if not pd.isna(cumul) else 0)

    plt.bar(years, new_adopt, width=3, label='New adoptions', alpha=0.7)
    plt.plot(years, cumul_adopt, marker='s', color='red', linewidth=2, label='Cumulative')
    plt.xlabel('Year', fontsize=12)
    plt.ylabel('% of segment', fontsize=12)
    plt.title('New vs Cumulative Adoption', fontsize=14, fontweight='bold')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'new_vs_cumulative.png'), dpi=150)
    plt.show()


def plot_individual_archetypes(csv_path, report_until=2050, output_dir='output'):
    """Create individual stacked plots for each archetype by technology."""
    import os

    df = pd.read_csv(csv_path)

    # Filter to reporting years
    df = df[df['year'] <= report_until]
    years = sorted(df['year'].unique())
    archetypes = sorted(df['archetype'].unique())

    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)

    # Get base technology names
    df['base_tech'] = df['technology'].apply(
        lambda x: x.rsplit('_', 1)[0] if x != 'no_cooling' else x
    )
    base_techs = sorted([t for t in df['base_tech'].unique() if t != 'no_cooling'])

    # Color map for technologies
    tech_colors = {
        'portable_ac': '#66c2a5',
        'split_ac': '#fc8d62',
        'central_ac': '#8da0cb',
        'heat_pump': '#e78ac3'
    }

    # Create individual plot for each archetype
    for archetype in archetypes:
        plt.figure(figsize=(10, 6))

        # Get data for this archetype (sum across segments, weighted)
        tech_data = {tech: [] for tech in base_techs}

        for y in years:
            for tech in base_techs:
                mask = (df['year'] == y) & (df['archetype'] == archetype) & (df['base_tech'] == tech)
                # Sum buildings across all segments
                total = df[mask]['buildings'].sum()
                tech_data[tech].append(total)

        # Create stacked bar
        bottom = [0] * len(years)
        for tech in base_techs:
            if sum(tech_data[tech]) > 0:  # Only plot if has data
                color = tech_colors.get(tech, '#999999')
                plt.bar(years, tech_data[tech], bottom=bottom, label=tech, color=color, width=3)
                bottom = [b + t for b, t in zip(bottom, tech_data[tech])]

        plt.xlabel('Year', fontsize=12)
        plt.ylabel('Number of Buildings with Active Cooling', fontsize=12)
        plt.title(f'Technology Adoption: {archetype}', fontsize=14, fontweight='bold')
        plt.legend(loc='upper left')
        plt.grid(True, alpha=0.3, axis='y')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, f'adoption_{archetype}.png'), dpi=150)
        plt.show()

    # --- Additional plot: Technology by segment for each archetype ---
    plot_technology_by_segment(df, years, archetypes, base_techs, tech_colors, output_dir)

    # --- Additional plot: Diffusion rate comparison ---
    plot_diffusion_comparison(df, years, archetypes, output_dir)


def plot_technology_by_segment(df, years, archetypes, base_techs, tech_colors, output_dir):
    """Show technology choices by income segment."""
    import os

    segments = ['high', 'mid', 'low']
    final_year = max(years)

    # Create subplot grid: one row per archetype, one column per segment
    fig, axes = plt.subplots(len(archetypes), 3, figsize=(15, 3*len(archetypes)), sharey=True)

    for i, arch in enumerate(archetypes):
        for j, seg in enumerate(segments):
            ax = axes[i, j] if len(archetypes) > 1 else axes[j]

            # Get data for this archetype-segment combination
            tech_pct = {}
            for tech in base_techs:
                mask = (df['year'] == final_year) & (df['archetype'] == arch) & \
                       (df['segment'] == seg) & (df['base_tech'] == tech)
                pct = df[mask]['active_pct'].sum()
                if pct > 0.1:
                    tech_pct[tech] = pct

            # Create pie chart or bar
            if tech_pct:
                colors = [tech_colors.get(t, '#999999') for t in tech_pct.keys()]
                ax.bar(range(len(tech_pct)), list(tech_pct.values()), color=colors)
                ax.set_xticks(range(len(tech_pct)))
                ax.set_xticklabels(list(tech_pct.keys()), rotation=45, ha='right', fontsize=8)
            else:
                ax.text(0.5, 0.5, 'No adoption', ha='center', va='center', transform=ax.transAxes)

            if i == 0:
                ax.set_title(f'{seg.capitalize()} Income', fontsize=11, fontweight='bold')
            if j == 0:
                ax.set_ylabel(f'{arch}\n(% active)', fontsize=9)

    fig.suptitle(f'Technology Choice by Archetype and Segment ({final_year})', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'tech_by_segment.png'), dpi=150)
    plt.show()


def plot_diffusion_comparison(df, years, archetypes, output_dir):
    """Compare diffusion rates across archetypes to show variability."""
    import os

    plt.figure(figsize=(12, 6))

    # Calculate new adoption rate per year for each archetype
    for arch in archetypes:
        new_adopt = []
        for y in years:
            mask = (df['year'] == y) & (df['archetype'] == arch)
            # Sum new adoption across all segments and technologies
            total_new = df[mask]['new_adoption_pct'].sum() / 3  # Average across 3 segments
            new_adopt.append(total_new)

        # Style based on archetype type
        if 'pre1980' in arch.lower():
            style = '--'
            marker = 's'
        elif 'post2000' in arch.lower():
            style = '-'
            marker = '^'
        else:
            style = '-.'
            marker = 'o'

        plt.plot(years, new_adopt, linestyle=style, marker=marker, linewidth=2,
                 markersize=8, label=arch)

    plt.xlabel('Year', fontsize=12)
    plt.ylabel('New Adoption Rate (% of segment)', fontsize=12)
    plt.title('Diffusion Rate Comparison by Archetype\n(Pre-1980: slower, Post-2000: faster)',
              fontsize=14, fontweight='bold')
    plt.legend(loc='upper left', fontsize=9)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'diffusion_comparison.png'), dpi=150)
    plt.show()


def plot_capacity_levels(csv_path, report_until=2050, output_dir='output'):
    """Show capacity level choices (25%, 50%, 75%, 100%) by archetype."""
    import os

    df = pd.read_csv(csv_path)
    df = df[df['year'] <= report_until]
    final_year = max(df['year'])

    # Extract capacity level from technology name
    def get_capacity(tech):
        if tech == 'no_cooling':
            return 0
        parts = tech.rsplit('_', 1)
        if len(parts) == 2 and parts[1].isdigit():
            return int(parts[1])
        return 100

    df['capacity'] = df['technology'].apply(get_capacity)

    archetypes = sorted(df['archetype'].unique())
    segments = ['high', 'mid', 'low']
    capacities = [25, 50, 75, 100]

    fig, axes = plt.subplots(2, 3, figsize=(15, 10))

    for idx, arch in enumerate(archetypes):
        ax = axes[idx // 3, idx % 3]

        width = 0.25
        x = range(len(capacities))

        for i, seg in enumerate(segments):
            cap_pct = []
            for cap in capacities:
                mask = (df['year'] == final_year) & (df['archetype'] == arch) & \
                       (df['segment'] == seg) & (df['capacity'] == cap)
                pct = df[mask]['active_pct'].sum()
                cap_pct.append(pct)
            ax.bar([xi + i*width for xi in x], cap_pct, width, label=seg)

        ax.set_title(arch, fontsize=11, fontweight='bold')
        ax.set_xticks([xi + width for xi in x])
        ax.set_xticklabels([f'{c}%' for c in capacities])
        ax.set_ylabel('Active adoption (%)')
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3, axis='y')

    fig.suptitle(f'Capacity Level Choice by Archetype and Segment ({final_year})',
                 fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'capacity_levels.png'), dpi=150)
    plt.show()


def plot_aggregated_adoption(csv_path, output_dir='output'):
    """Plot adoption rates from aggregated summary (20 building categories).

    Args:
        csv_path: Path to adoption_summary_aggregated.csv
        output_dir: Directory to save plot
    """
    import os

    df = pd.read_csv(csv_path)

    # Get year columns (numeric)
    year_cols = [c for c in df.columns if c.isdigit()]
    years = [int(c) for c in year_cols]

    # Separate residential and non-residential
    residential_prefixes = ['SFH', 'MFH']
    df['is_residential'] = df['building_category'].apply(
        lambda x: any(x.startswith(p) for p in residential_prefixes)
    )

    df_res = df[df['is_residential']]
    df_nonres = df[~df['is_residential']]

    # Create figure with 2 subplots
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Plot 1: Residential
    ax1 = axes[0]
    for _, row in df_res.iterrows():
        values = [row[str(y)] for y in years]
        ax1.plot(years, values, marker='o', linewidth=2, label=row['building_category'])

    ax1.set_xlabel('Year', fontsize=12)
    ax1.set_ylabel('Buildings with cooling (%)', fontsize=12)
    ax1.set_title('Residential Buildings', fontsize=14, fontweight='bold')
    ax1.legend(loc='upper left', fontsize=8)
    ax1.grid(True, alpha=0.3)
    ax1.set_ylim(0, 100)

    # Plot 2: Non-residential
    ax2 = axes[1]
    for _, row in df_nonres.iterrows():
        values = [row[str(y)] for y in years]
        ax2.plot(years, values, marker='s', linewidth=2, label=row['building_category'])

    ax2.set_xlabel('Year', fontsize=12)
    ax2.set_ylabel('Buildings with cooling (%)', fontsize=12)
    ax2.set_title('Non-Residential Buildings', fontsize=14, fontweight='bold')
    ax2.legend(loc='upper left', fontsize=8)
    ax2.grid(True, alpha=0.3)
    ax2.set_ylim(0, 100)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'adoption_by_category.png'), dpi=150)
    plt.show()

    # Also create a single combined plot with all categories
    plt.figure(figsize=(12, 7))

    # Use different line styles for residential vs non-residential
    for _, row in df_res.iterrows():
        values = [row[str(y)] for y in years]
        plt.plot(years, values, marker='o', linewidth=2, linestyle='-', label=row['building_category'])

    for _, row in df_nonres.iterrows():
        values = [row[str(y)] for y in years]
        plt.plot(years, values, marker='s', linewidth=1.5, linestyle='--', label=row['building_category'])

    plt.xlabel('Year', fontsize=12)
    plt.ylabel('Buildings with cooling (%)', fontsize=12)
    plt.title('Cooling Adoption by Building Category\n(solid=residential, dashed=non-residential)',
              fontsize=14, fontweight='bold')
    plt.legend(loc='upper left', fontsize=7, ncol=2)
    plt.grid(True, alpha=0.3)
    plt.ylim(0, 100)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'adoption_all_categories.png'), dpi=150)
    plt.show()

    print(f"Plots saved to {output_dir}/adoption_by_category.png and adoption_all_categories.png")
