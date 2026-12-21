"""Technology mix of the active cooling stock over time.

    python plots/plot_technology_mix.py [batch_dir]

Writes into <batch>/plots/:
  technology_mix.png          stacked areas, residential active stock by base
                              technology, 3 climate panels (no-passive scenario)
  technology_mix_2050.png     grouped bars: mix in 2050 per scenario and climate
"""

import os
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, out_dir, INK,
                        SCENARIO_LABEL, CLIMATE_LABEL)

CLIMATES = ['ICHEC_RCP45', 'ICHEC_RCP85', 'MOHC_RCP85']   # overridden per batch in main()
SCENARIOS = ['none', 'high_ren03']
TECH_ORDER = ['portable_ac', 'split_ac', 'central_ac', 'heat_pump']
TECH_LABEL = {'portable_ac': 'Portable AC', 'split_ac': 'Split AC',
              'central_ac': 'Central AC', 'heat_pump': 'Heat pump'}
TECH_COLOR = {'portable_ac': '#eda100', 'split_ac': '#2a78d6',
              'central_ac': '#86b6ef', 'heat_pump': '#1baf7a'}


def base_tech(t):
    return t.rsplit('_', 1)[0] if t.rsplit('_', 1)[-1].isdigit() else t


def residential_mix(run_dir):
    """DataFrame year x base_tech: active residential buildings (thousands).
    Returns None when the run is absent from this batch."""
    f = os.path.join(run_dir, 'adoption_results.csv')
    if not os.path.exists(f):
        return None
    df = pd.read_csv(f)
    df = df[df['building_category'].str.strip().str.startswith(('SFH', 'MFH'))].copy()
    df['tech'] = df['technology'].map(base_tech)
    df = df[df['tech'] != 'no_cooling']
    g = df.groupby(['year', 'tech'])['buildings'].sum().unstack(fill_value=0) / 1e3
    return g.reindex(columns=[t for t in TECH_ORDER if t in g.columns], fill_value=0)


def mix_over_time(batch, out, scen='none'):
    fig, axes = plt.subplots(1, len(CLIMATES), figsize=(4.6 * len(CLIMATES), 5),
                             sharey=True, squeeze=False)
    axes = axes[0]
    for ax, climate in zip(axes, CLIMATES):
        clean(ax, axis='both')
        g = residential_mix(os.path.join(batch, f'{climate}_{scen}'))
        if g is None:
            continue
        ax.stackplot(g.index, [g[t] for t in g.columns],
                     labels=[TECH_LABEL[t] for t in g.columns],
                     colors=[TECH_COLOR[t] for t in g.columns], alpha=0.9)
        ax.set_title(CLIMATE_LABEL[climate], fontsize=11.5, color=INK)
        ax.set_xlabel('Year')
        ax.set_xlim(g.index.min(), g.index.max())
    axes[0].set_ylabel('Residential buildings with active cooling (thousands)')
    axes[0].legend(frameon=False, fontsize=9.5, loc='upper left')
    fig.suptitle(f'Technology mix of the cooling stock - {SCENARIO_LABEL[scen]}',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(os.path.join(out, 'technology_mix.png'), dpi=200)
    plt.close(fig)
    print('  technology_mix.png')


def mix_2050_bars(batch, out, year=2050):
    fig, ax = plt.subplots(figsize=(12, 6.5))
    clean(ax)
    groups = [(c, s) for c in CLIMATES for s in SCENARIOS]
    x = np.arange(len(groups))
    bottoms = np.zeros(len(groups))
    shares = {}
    for gi, (c, s) in enumerate(groups):
        g = residential_mix(os.path.join(batch, f'{c}_{s}'))
        if g is None or year not in g.index:
            shares[gi] = {}
            continue
        row = g.loc[year]
        shares[gi] = 100 * row / row.sum()
    for t in TECH_ORDER:
        vals = np.array([shares[gi].get(t, 0) for gi in range(len(groups))])
        ax.bar(x, vals, 0.62, bottom=bottoms, color=TECH_COLOR[t], label=TECH_LABEL[t])
        for xi, (v, b) in enumerate(zip(vals, bottoms)):
            if v > 6:
                ax.text(xi, b + v / 2, f'{v:.0f}%', ha='center', va='center',
                        fontsize=14, color='white', fontweight='bold')
        bottoms += vals
    ax.set_xticks(x)
    ax.set_xticklabels([f'{CLIMATE_LABEL[c].split(" (")[0]}\n{"no passive" if s == "none" else "passive high 3%"}'
                        for c, s in groups], fontsize=16)
    ax.set_ylabel(f'Share of active cooling stock in {year} (%)', fontsize=17)
    ax.tick_params(axis='y', labelsize=16)
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=15, ncol=4, loc='upper center', bbox_to_anchor=(0.5, 1.1))
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'technology_mix_2050.png'), dpi=200)
    plt.close(fig)
    print('  technology_mix_2050.png')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    global CLIMATES
    CLIMATES = available_climates(batch)
    out = out_dir(batch)
    print(f'writing to {out}/')
    mix_over_time(batch, out)
    mix_2050_bars(batch, out)


if __name__ == '__main__':
    main()
