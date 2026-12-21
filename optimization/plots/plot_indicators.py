"""Headline indicators - the figures the paper and the presentation are built on.

Reads scenario_summary.csv (written by every run): residential only, dwelling-weighted
adoption, degree-hours per household per year, physical energy, real money.

    python plots/plot_indicators.py [batch_dir]

Writes into <batch>/plots/:
  indicators_overview.png    4 panels: adoption / residual heat / electricity / cost
  equity_by_income.png       adoption and residual heat per income segment
  comfort_poverty.png        share of households above the 300 Kh comfort threshold
  target_achievement.png     when the comfort floor is met, by market capacity
"""

import os
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, out_dir,
                        INK, SEC, MUT, SEGCOL, CLIMATE_LABEL, OBS_YEARS, OBS_VALS,
                        C_NONE, C_LOW, C_HIGH)

COMFORT_KH = 1200   # 2010 comfort level (hindcast ~1,250 Kh)

# main scenarios shown in the overview (label, folder suffix, colour, linestyle)
MAIN = [('No passive', 'none', C_NONE, '-'),
        ('Passive low (1.5%/yr)', 'low', C_LOW, '-'),
        ('Passive high (1.5%/yr)', 'high', C_HIGH, '-'),
        ('Passive low (3%/yr)', 'low_ren03', C_LOW, (0, (4, 2))),
        ('Passive high (3%/yr)', 'high_ren03', C_HIGH, (0, (4, 2)))]


def summary(batch, run):
    p = os.path.join(batch, run, 'scenario_summary.csv')
    return pd.read_csv(p) if os.path.exists(p) else None


def indicators_overview(batch, out, climates):
    panels = [('adoption_pct_dwellings', 'Dwellings with cooling (%)', 'Who has cooling'),
              ('residual_kh_per_household', 'Degree-hours above 26 C\nper household per year',
               'How much heat is still endured'),
              ('electricity_twh', 'Cooling electricity (TWh/yr)', 'What it costs the grid'),
              ('cost_eur_per_dwelling_yr', 'EUR per dwelling per year',
               'What it costs households')]
    # one row per indicator, one column per climate
    fig, axes = plt.subplots(len(panels), len(climates),
                             figsize=(5.4 * len(climates), 3.0 * len(panels)),
                             sharex=True, squeeze=False)
    for ci, climate in enumerate(climates):
        for pi, (col, ylab, title) in enumerate(panels):
            ax = axes[pi][ci]
            clean(ax, axis='both')
            for lab, suffix, c, ls in MAIN:
                d = summary(batch, f'{climate}_{suffix}')
                if d is None:
                    continue
                ax.plot(d.year, d[col], color=c, ls=ls, lw=2.0,
                        label=lab if (pi == 0 and ci == 0) else None)
            if col == 'adoption_pct_dwellings':
                ax.plot(OBS_YEARS, OBS_VALS, 'o', color=INK, ms=5,
                        label='Observed' if ci == 0 else None)
                ax.set_ylim(0, 105)
            if col == 'residual_kh_per_household':
                ax.axhline(COMFORT_KH, color=SEC, lw=1, ls=':')
                ax.text(2026, COMFORT_KH * 1.3, f'{COMFORT_KH} Kh comfort threshold',
                        fontsize=8, color=SEC)
            if pi == 0:
                ax.set_title(CLIMATE_LABEL[climate], fontsize=11.5, color=INK)
            if ci == 0:
                ax.set_ylabel(ylab, fontsize=9.5)
                ax.text(0.02, 0.92, title, transform=ax.transAxes, fontsize=9.5,
                        color=SEC, va='top')
            if pi == len(panels) - 1:
                ax.set_xlabel('Year')
    axes[0][0].legend(frameon=False, fontsize=8, loc='lower right')
    fig.suptitle('Cost-optimal cooling: four headline indicators (residential, Vienna)',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(os.path.join(out, 'indicators_overview.png'), dpi=200)
    plt.close(fig)
    print('  indicators_overview.png')


def equity_by_income(batch, out, climate):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 6))
    for ax in (a1, a2):
        clean(ax, axis='both')
        ax.tick_params(labelsize=17)
    for scen, ls, slab in [('none', '-', 'no passive'), ('high_ren03', (0, (4, 2)), 'passive high 3%/yr')]:
        d = summary(batch, f'{climate}_{scen}')
        if d is None:
            continue
        for seg in ['high', 'mid', 'low']:
            a1.plot(d.year, d[f'adoption_pct_{seg}'], color=SEGCOL[seg], ls=ls, lw=2.6,
                    label=f'{seg} income, {slab}' if True else None)
            a2.plot(d.year, d[f'residual_kh_{seg}'], color=SEGCOL[seg], ls=ls, lw=2.6)
    a1.set_ylabel('Dwellings with cooling (%)', fontsize=18)
    a1.set_ylim(0, 105)
    a1.set_xlabel('Year', fontsize=18)
    a1.legend(frameon=False, fontsize=13, loc='lower right')
    a2.set_ylabel('Degree-hours above 26 °C\nper household per year', fontsize=18)
    a2.set_xlabel('Year', fontsize=18)
    fig.suptitle('The comfort gap between income groups',
                 fontsize=20, x=0.01, ha='left', color=INK)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(os.path.join(out, 'equity_by_income.png'), dpi=200)
    plt.close(fig)
    print('  equity_by_income.png')


def comfort_poverty(batch, out, climates):
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    clean(ax, axis='both')
    for climate in climates:
        for lab, suffix, c, ls in [('no passive', 'none', C_NONE, '-'),
                                   ('passive high 3%/yr', 'high_ren03', C_HIGH, '-')]:
            d = summary(batch, f'{climate}_{suffix}')
            if d is None:
                continue
            style = ls if climate == climates[0] else (0, (4, 2))
            ax.plot(d.year, d[f'households_above_{COMFORT_KH}kh_pct'], color=c, ls=style, lw=2.2,
                    label=f'{CLIMATE_LABEL[climate].split(" (")[0]}, {lab}')
    ax.set_xlabel('Year')
    ax.set_ylabel(f'Households above {COMFORT_KH} Kh per year (%)')
    ax.set_ylim(0, 105)
    ax.legend(frameon=False, fontsize=9.5)
    ax.set_title('Cooling poverty: share of households left in the heat',
                 fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'comfort_poverty.png'), dpi=200)
    plt.close(fig)
    print('  comfort_poverty.png')


def target_achievement(batch, out, hard='MOHC_RCP85'):
    """When is the comfort floor met, and at what market capacity?"""
    variants = [('Current market pace', f'{hard}_none_floor' + str(COMFORT_KH) + '', C_NONE, '-'),
                ('Current pace + passive', f'{hard}_high_ren03_floor' + str(COMFORT_KH) + '', C_HIGH, '-'),
                ('Capacity x2', f'{hard}_none_floor' + str(COMFORT_KH) + '_ramp2.0', C_NONE, (0, (4, 2))),
                ('Capacity x2 + passive', f'{hard}_high_ren03_floor' + str(COMFORT_KH) + '_ramp2.0', C_HIGH, (0, (4, 2))),
                ('Unlimited (bound)', f'{hard}_none_floor' + str(COMFORT_KH) + '_capfree', MUT, (0, (1, 1.5)))]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 5), width_ratios=[1.3, 1])
    clean(a1, axis='both')
    clean(a2, axis='x')
    labels, years = [], []
    for lab, run, c, ls in variants:
        d = summary(batch, run)
        t = os.path.join(batch, run, 'comfort_target.csv')
        if d is None:
            continue
        a1.plot(d.year, d.residual_kh_per_household, color=c, ls=ls, lw=2.2, label=lab)
        if os.path.exists(t):
            tt = pd.read_csv(t)
            met = tt[tt.target_met]
            labels.append(lab)
            years.append(int(met.year.iloc[0]) if len(met) else np.nan)
    a1.axhline(COMFORT_KH, color=SEC, lw=1.2, ls=':')
    a1.text(2026, COMFORT_KH * 1.3, f'{COMFORT_KH} Kh target', fontsize=9, color=SEC)
    a1.axvline(2040, color=SEC, lw=1, ls=':', alpha=0.6)
    a1.text(2040.5, a1.get_ylim()[1] * 0.9, 'target year', fontsize=9, color=SEC)
    a1.set_xlabel('Year')
    a1.set_ylabel('Degree-hours above 26 C per household per year')
    a1.legend(frameon=False, fontsize=9)
    a1.set_title('Residual heat under the comfort target', fontsize=12.5, color=INK, loc='left')

    ypos = np.arange(len(labels))[::-1]
    vals = [y if not np.isnan(y) else 2085 for y in years]
    a2.barh(ypos, [v - 2025 for v in vals], 0.6,
            color=[MUT if np.isnan(y) else C_HIGH for y in years], left=2025)
    for yp, v, raw in zip(ypos, vals, years):
        a2.text(v + 0.7, yp, str(int(raw)) if not np.isnan(raw) else 'never',
                va='center', fontsize=10.5, color=INK, fontweight='bold')
    a2.set_yticks(ypos)
    a2.set_yticklabels(labels, fontsize=10)
    a2.set_xlim(2025, 2092)
    a2.axvline(2040, color=SEC, lw=1.2, ls=':')
    a2.set_xlabel('Year the target is first met')
    a2.set_title('Market capacity decides when', fontsize=12.5, color=INK, loc='left')
    fig.suptitle(f'Reaching the comfort target - {CLIMATE_LABEL[hard]}',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(os.path.join(out, 'target_achievement.png'), dpi=200)
    plt.close(fig)
    print('  target_achievement.png')


def target_achievement_with_history(batch, out, hard='MOHC_RCP85'):
    """target_achievement left panel, extended with the simulation hindcast 2010-2024."""
    import pandas as _pd
    variants = [('Current market pace', f'{hard}_none_floor' + str(COMFORT_KH) + '', C_NONE, '-'),
                ('Current pace + passive', f'{hard}_high_ren03_floor' + str(COMFORT_KH) + '', C_HIGH, '-'),
                ('Capacity x2', f'{hard}_none_floor' + str(COMFORT_KH) + '_ramp2.0', C_NONE, (0, (4, 2))),
                ('Capacity x2 + passive', f'{hard}_high_ren03_floor' + str(COMFORT_KH) + '_ramp2.0', C_HIGH, (0, (4, 2))),
                ('Unlimited delivery (bound)', f'{hard}_none_floor' + str(COMFORT_KH) + '_capfree', MUT, (0, (1, 1.5)))]
    hind = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), 'simulation', 'output', 'run_in', '2026-09-15',
        'ICHEC_RCP45', 'sim_yearly_results.csv')

    fig, ax = plt.subplots(figsize=(10.5, 6))
    clean(ax, axis='both')
    h_end = None
    if os.path.exists(hind):
        h = _pd.read_csv(hind); h = h[h.year <= 2024]
        ax.plot(h.year, h.unmet_kh_total / h.dwellings_total, color=INK, lw=2.4,
                label='Historical (simulation hindcast)')
        h_end = (h.year.iloc[-1], (h.unmet_kh_total / h.dwellings_total).iloc[-1])
    for lab, run, c, ls in variants:
        d = summary(batch, run)
        if d is None:
            continue
        xs = list(d.year); vs = list(d.residual_kh_per_household)
        if h_end is not None:          # branch visually from the end of the hindcast
            xs = [h_end[0]] + xs; vs = [h_end[1]] + vs
        ax.plot(xs, vs, color=c, ls=ls, lw=2.4, label=lab)
    ax.axhline(COMFORT_KH, color=SEC, lw=1.6, ls=':')
    ax.text(2078, COMFORT_KH * 1.15, f'{COMFORT_KH} Kh target', fontsize=14, color=SEC, ha='right')
    ax.axvline(2040, color=SEC, lw=1.2, ls=':', alpha=0.6)
    ax.set_xlabel('Year', fontsize=18)
    ax.set_ylabel('Degree-hours above 26 °C\nper household per year', fontsize=18)
    ax.tick_params(labelsize=17)
    ax.set_xlim(2010, 2080)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=14, loc='upper right')
    ax.set_title('Reaching the comfort target', fontsize=20, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'target_achievement_2.png'), dpi=200)
    plt.close(fig)
    print('  target_achievement_2.png')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    out = out_dir(batch)
    climates = available_climates(batch)
    print(f'writing to {out}/')
    indicators_overview(batch, out, climates)
    equity_by_income(batch, out, climates[0])
    comfort_poverty(batch, out, climates)
    if os.path.exists(os.path.join(batch, 'MOHC_RCP85_none_floor' + str(COMFORT_KH) + '')):
        target_achievement(batch, out)
        target_achievement_with_history(batch, out)
    else:
        print('  (no comfort-floor runs in this batch - skipped target_achievement)')


if __name__ == '__main__':
    main()
