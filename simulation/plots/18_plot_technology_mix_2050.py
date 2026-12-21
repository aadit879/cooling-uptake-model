"""Figure 18: technology mix in 2050, one stacked bar per scenario.

Counterpart of the optimization's technology_mix_2050.png (same colours,
same technology order, shares of the installed cooling stock in dwellings).

Usage:  python plots/18_plot_technology_mix_2050.py [batch_dir] [year]
PNG: <batch>/fig18_technology_mix_2050.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# same order/colours as optimization/plots/plot_technology_mix.py
TECH_ORDER = ['portable_ac', 'split_ac', 'central_cooling', 'heat_pump']
TECH_LABEL = {'portable_ac': 'Portable AC', 'split_ac': 'Split AC',
              'central_cooling': 'Central cooling', 'heat_pump': 'Heat pump'}
TECH_COLOR = {'portable_ac': '#eda100', 'split_ac': '#2a78d6',
              'central_cooling': '#86b6ef', 'heat_pump': '#1baf7a'}
GROUPS = [('ICHEC_RCP45', 'RCP4.5\nno passive'),
          ('ICHEC_RCP45_passive_high', 'RCP4.5\npassive high'),
          ('MOHC_RCP85', 'RCP8.5\nno passive'),
          ('MOHC_RCP85_passive_high', 'RCP8.5\npassive high')]
INK, MUTED, GRID, SURFACE = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb'

plt.rcParams.update({
    'figure.facecolor': SURFACE, 'axes.facecolor': SURFACE,
    'savefig.facecolor': SURFACE, 'font.family': 'sans-serif',
    'font.size': 10, 'text.color': INK, 'axes.edgecolor': MUTED,
    'axes.labelcolor': INK, 'xtick.color': MUTED, 'ytick.color': MUTED,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.8,
    'axes.axisbelow': True, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.spines.left': False,
    'legend.frameon': False,
})


def scenario_dirs(batch):
    return sorted(p for p in batch.iterdir()
                  if p.is_dir() and (p / 'sim_tech_results.csv').exists())


def latest_batch():
    cands = [p for p in (SIM_DIR / 'output' / 'run_in').iterdir()
             if p.is_dir() and len(scenario_dirs(p)) >= 2]
    if not cands:
        sys.exit('no scenario batch found')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()
    year = int(sys.argv[2]) if len(sys.argv) > 2 else 2050

    groups = [(s, lab) for s, lab in GROUPS
              if (batch / s / 'sim_tech_results.csv').exists()]
    if not groups:
        sys.exit('no matching scenario folders in ' + str(batch))

    shares = []
    for scen, _ in groups:
        t = pd.read_csv(batch / scen / 'sim_tech_results.csv')
        s = (t[t.year == year].groupby('tech').dwelling_units.sum()
             .reindex(TECH_ORDER).fillna(0))
        shares.append(100 * s / s.sum())

    fig, ax = plt.subplots(figsize=(1.9 * len(groups) + 3.5, 5.0))
    x = np.arange(len(groups))
    bottoms = np.zeros(len(groups))
    for tech in TECH_ORDER:
        vals = np.array([sh[tech] for sh in shares])
        ax.bar(x, vals, 0.62, bottom=bottoms, color=TECH_COLOR[tech],
               label=TECH_LABEL[tech])
        for xi, (v, b) in enumerate(zip(vals, bottoms)):
            if v > 6:
                ax.text(xi, b + v / 2, f'{v:.0f}%', ha='center', va='center',
                        fontsize=8.5, color='white', fontweight='bold')
        bottoms += vals

    ax.set_xticks(x)
    ax.set_xticklabels([lab for _, lab in groups], fontsize=9)
    ax.set_ylabel(f'share of installed cooling stock in {year} (%)')
    ax.set_ylim(0, 100)
    ax.legend(fontsize=9, ncol=4, loc='upper center', bbox_to_anchor=(0.5, 1.12))
    ax.set_title(f'Technology mix in {year} (residential)', loc='left',
                 fontweight='bold', pad=26)

    fig.tight_layout()
    (batch / 'plots').mkdir(exist_ok=True)
    path = batch / 'plots' / f'fig18_technology_mix_{year}.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
