"""Figure 9: units bought per year by technology (dwelling units).

Stacked bars per year: dwelling_bought (first-time + replacements together)
split by technology - the sales-market view complementing the stock view.

Usage:  python plots/9_plot_purchases_by_tech.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig9_purchases_by_tech.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# Display merge: heat_pump + central_cooling -> one HP-systems band
# (model/CSVs keep them separate)
TECH_COLORS = {'portable_ac': '#2a78d6', 'split_ac': '#eb6834',
               'hp_systems': '#1baf7a'}
TECH_LABELS = {'portable_ac': 'Portable AC', 'split_ac': 'Split AC',
               'hp_systems': 'Heat pump (indiv. + central)'}
TECH_ORDER = ['portable_ac', 'split_ac', 'hp_systems']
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


def main():
    if len(sys.argv) > 1:
        run_dir = Path(sys.argv[1])
    else:
        # Accept both layouts: a flat run folder holding the CSVs directly,
        # and a scenario batch (<date>/ICHEC_RCP45/...). In a batch the
        # BASELINE scenario supplies the data but the figures go to the
        # batch-level plots/ folder, like the 2026-09-13 layout.
        base = SIM_DIR / 'output' / 'run_in'
        candidates = [p for p in base.iterdir()
                      if p.is_dir() and (p / 'sim_yearly_results.csv').exists()]
        candidates += [p / 'ICHEC_RCP45' for p in base.iterdir()
                       if (p / 'ICHEC_RCP45' / 'sim_yearly_results.csv').exists()]
        run_dir = max(candidates,
                      key=lambda p: (p / 'sim_yearly_results.csv').stat().st_mtime)
    # batch layout -> batch-level plots/; flat layout -> own plots/
    out = (run_dir.parent if run_dir.name == 'ICHEC_RCP45' else run_dir) / 'plots'
    out.mkdir(exist_ok=True)

    t = pd.read_csv(run_dir / 'sim_tech_results.csv')
    t['tech'] = t['tech'].replace({'heat_pump': 'hp_systems',
                                   'central_cooling': 'hp_systems'})
    piv = (t.groupby(['year', 'tech'])['dwelling_bought'].sum()
             .unstack().reindex(columns=TECH_ORDER).fillna(0) / 1000)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    bottom = None
    for tech in TECH_ORDER:
        ax.bar(piv.index, piv[tech], bottom=bottom,
               color=TECH_COLORS[tech], label=TECH_LABELS[tech],
               edgecolor=SURFACE, linewidth=0.6)
        bottom = piv[tech] if bottom is None else bottom + piv[tech]

    ax.set_ylabel('dwelling units bought per year (thousand)')
    ax.set_xlim(2009, 2051)

    top = piv.sum(axis=1).max() * 1.12
    ax.set_ylim(0, top)
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, top * 0.98, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, top * 0.98, 'projection', color=MUTED, fontsize=8,
            va='top')

    ax.set_title('Yearly purchases by technology (dwelling units, '
                 'first-time + replacement)', loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=9)

    path = out / 'fig9_purchases_by_tech.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
