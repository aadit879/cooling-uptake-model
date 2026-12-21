"""Cooling electricity across scenarios - where the variation actually is.

Adoption converges (~70% by 2050 in every run) while cooling electricity spans a
factor of ~2 across climate and passive scenarios. These figures show that.

    python plots/plot_electricity_demand.py [batch_dir]

Writes into <batch>/plots/:
  electricity_trajectories.png   annual cooling electricity over time, 3 climate panels
  electricity_vs_adoption.png    all 15 runs: same adoption, very different energy
  electricity_totals_bars.png    cumulative cooling electricity per scenario
  cost_trajectories.png          discounted system cost over time (the money view)
"""

import os
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, residential_adoption, cost_by_year, cost_totals,
                        out_dir, INK, SEC, MUT, SCENARIO_LABEL, SCENARIO_STYLE, CLIMATE_LABEL,
                        C_NONE, C_LOW, C_HIGH)

CLIMATES = ['ICHEC_RCP45', 'ICHEC_RCP85', 'MOHC_RCP85']   # overridden per batch in main()
SCENARIOS = ['none', 'low', 'high', 'low_ren03', 'high_ren03']
TWH = 1e9  # kWh -> TWh

CLIMATE_MARKER = {'ICHEC_RCP45': 'o', 'ICHEC_RCP85': 's', 'MOHC_RCP85': 'D'}


def annual_twh(run_dir):
    """Physical cooling electricity (TWh per YEAR) at each snapshot - undiscounted.
    cost_breakdown stores the 5-year-period total, so divide by 5."""
    d = cost_by_year(run_dir)
    return d['year'].to_numpy(), (d['electricity_kwh'] / TWH / 5.0).to_numpy()


def total_twh(run_dir):
    """Cumulative physical cooling electricity 2025-2080 (TWh)."""
    return cost_totals(run_dir)['electricity_kwh'] / TWH


def trajectories(batch, out):
    fig, axes = plt.subplots(1, len(CLIMATES), figsize=(4.6 * len(CLIMATES), 5), sharey=True, squeeze=False)
    axes = axes[0]
    for ax, climate in zip(axes, CLIMATES):
        clean(ax, axis='both')
        for scen in SCENARIOS:
            path = os.path.join(batch, f'{climate}_{scen}')
            if not os.path.exists(os.path.join(path, 'cost_breakdown.csv')):
                continue
            col, ls = SCENARIO_STYLE[scen]
            y, e = annual_twh(path)
            ax.plot(y, e, color=col, ls=ls, lw=2.0,
                    label=SCENARIO_LABEL[scen] if ax is axes[0] else None)
        ax.set_title(CLIMATE_LABEL[climate], fontsize=15, color=INK)
        ax.set_xlabel('Year', fontsize=15)
        ax.set_xticks(range(2030, 2081, 10))
    axes[0].set_ylabel('Cooling electricity (TWh per year)', fontsize=16)
    for ax in axes:
        ax.tick_params(labelsize=14)
    axes[0].legend(frameon=False, fontsize=9, loc='upper left')
    fig.suptitle('Cooling electricity: climate sets the level, passive renovation cuts it',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(os.path.join(out, 'electricity_trajectories.png'), dpi=200)
    plt.close(fig)
    print('  electricity_trajectories.png')


def elec_vs_adoption(batch, out, year=2050):
    fig, ax = plt.subplots(figsize=(9.5, 6))
    clean(ax, axis='both')
    for climate in CLIMATES:
        for scen in SCENARIOS:
            path = os.path.join(batch, f'{climate}_{scen}')
            if not os.path.exists(os.path.join(path, 'adoption_summary.csv')):
                continue
            ys, vs = residential_adoption(path)
            adopt = dict(zip(ys, vs))[year]
            elec = total_twh(path)
            col, _ = SCENARIO_STYLE[scen]
            ax.scatter(adopt, elec, s=130, marker=CLIMATE_MARKER[climate], color=col,
                       edgecolors='white', linewidths=1.5, zorder=3)
    # spans
    all_ad, all_el = [], []
    for climate in CLIMATES:
        for scen in SCENARIOS:
            path = os.path.join(batch, f'{climate}_{scen}')
            ys, vs = residential_adoption(path)
            all_ad.append(dict(zip(ys, vs))[year])
            all_el.append(total_twh(path))
    ax.annotate('', xy=(min(all_ad), min(all_el) * 0.93), xytext=(max(all_ad), min(all_el) * 0.93),
                arrowprops=dict(arrowstyle='<->', color=SEC, lw=1.4))
    ax.text(np.mean(all_ad), min(all_el) * 0.86,
            f'adoption spread {max(all_ad) - min(all_ad):.1f} pp', ha='center', fontsize=10.5, color=SEC)
    ax.annotate('', xy=(min(all_ad) * 0.985, min(all_el)), xytext=(min(all_ad) * 0.985, max(all_el)),
                arrowprops=dict(arrowstyle='<->', color=SEC, lw=1.4))
    ax.text(min(all_ad) * 0.982, np.mean(all_el), f'electricity spread\n{max(all_el) / min(all_el):.1f}x',
            ha='right', va='center', fontsize=10.5, color=SEC)

    handles = [plt.Line2D([], [], marker=CLIMATE_MARKER[c], ls='', color=MUT, ms=9,
                          label=CLIMATE_LABEL[c]) for c in CLIMATES]
    handles += [plt.Line2D([], [], marker='o', ls='', color=SCENARIO_STYLE[s][0], ms=9,
                           label=SCENARIO_LABEL[s]) for s in SCENARIOS]
    ax.legend(handles=handles, frameon=False, fontsize=9, loc='upper left', ncol=1)
    ax.set_xlabel(f'Residential buildings with cooling in {year} (%)')
    ax.set_ylabel('Cumulative cooling electricity 2025-2080 (TWh)')
    ax.set_title('Every scenario cools about the same share of Vienna -\n'
                 'but with up to twice the electricity', fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'electricity_vs_adoption.png'), dpi=200)
    plt.close(fig)
    print('  electricity_vs_adoption.png')


def elec_bars(batch, out):
    fig, ax = plt.subplots(figsize=(10, 5.5))
    clean(ax)
    x = np.arange(len(CLIMATES))
    w = 0.16
    for i, scen in enumerate(SCENARIOS):
        vals = []
        for climate in CLIMATES:
            path = os.path.join(batch, f'{climate}_{scen}')
            vals.append(total_twh(path))
        col, ls = SCENARIO_STYLE[scen]
        pos = x + (i - 2) * w
        hatch = '//' if ls != '-' else None
        ax.bar(pos, vals, w, color=col, hatch=hatch, edgecolor='white',
               label=SCENARIO_LABEL[scen])
        for p, v in zip(pos, vals):
            ax.text(p, v + max(vals) * 0.01, f'{v:.0f}', ha='center', fontsize=8.5, color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels([CLIMATE_LABEL[c] for c in CLIMATES], fontsize=10.5)
    ax.set_ylabel('Cumulative cooling electricity 2025-2080 (TWh)')
    ax.legend(frameon=False, fontsize=9.5, ncol=2)
    ax.set_title('Cooling electricity by climate and passive scenario', fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'electricity_totals_bars.png'), dpi=200)
    plt.close(fig)
    print('  electricity_totals_bars.png')


def cost_trajectories(batch, out):
    """Two rows: SYSTEM COST (money actually spent: equipment + maintenance +
    electricity, rising) and WELFARE COST (monetized discomfort of the un-cooled,
    falling). Splitting them avoids the misleading single 'total' curve."""
    fig, axes = plt.subplots(2, len(CLIMATES), figsize=(4.6 * len(CLIMATES), 8.5), sharex=True, sharey='row', squeeze=False)
    for row, (title, ylab) in enumerate([
            ('System cost - money actually spent (equipment + maintenance + electricity)',
             'Spending per 5-year period\n(billion EUR, constant 2025 prices)'),
            ('Welfare cost - monetized discomfort of households without cooling',
             'Discomfort cost per 5-year period\n(billion EUR, constant 2025 prices)')]):
        for ax, climate in zip(axes[row], CLIMATES):
            clean(ax, axis='both')
            for scen in SCENARIOS:
                path = os.path.join(batch, f'{climate}_{scen}')
                if not os.path.exists(os.path.join(path, 'cost_breakdown.csv')):
                    continue
                d = cost_by_year(path)
                if 'total_eur_real' not in d.columns:
                    print('  (skipped cost_trajectories: batch has no *_real columns)')
                    plt.close(fig)
                    return
                col, ls = SCENARIO_STYLE[scen]
                if row == 0:
                    vals = (d['investment_eur_real'] + d['maintenance_eur_real']
                            + d['electricity_eur_real']) / 1e9
                else:
                    vals = d['discomfort_penalty_eur_real'] / 1e9
                ax.plot(d['year'], vals, color=col, ls=ls, lw=2.0,
                        label=SCENARIO_LABEL[scen] if (row == 0 and ax is axes[0][0]) else None)
            if row == 0:
                ax.set_title(CLIMATE_LABEL[climate], fontsize=11.5, color=INK)
            if ax is axes[row][0]:
                ax.set_ylabel(ylab, fontsize=10)
            ax.text(0.02, 0.94, title if ax is axes[row][0] else '', transform=ax.transAxes,
                    fontsize=10.5, color=SEC, va='top')
        for ax in axes[1]:
            ax.set_xlabel('Year')
    axes[0][0].legend(frameon=False, fontsize=8.5, loc='center left')
    fig.suptitle('Buying cooling converts a large welfare cost into a smaller money cost',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(os.path.join(out, 'cost_trajectories.png'), dpi=200)
    plt.close(fig)
    print('  cost_trajectories.png')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    global CLIMATES
    CLIMATES = available_climates(batch)
    out = out_dir(batch)
    print(f'writing to {out}/')
    trajectories(batch, out)
    elec_vs_adoption(batch, out)
    elec_bars(batch, out)
    cost_trajectories(batch, out)


if __name__ == '__main__':
    main()
