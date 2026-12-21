"""Figure 5: installed cooling stock by technology (dwelling units), stacked.

Usage:  python plots/5_plot_tech_stock.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig5_tech_stock.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# categorical palette (validated, light mode); same tech colors as fig 6/7.
# Display merge: heat_pump + central_cooling are both hydronic HP-based
# cooling -> one band (model/CSVs keep them separate).
TECH_COLORS = {'portable_ac': '#2a78d6', 'split_ac': '#eb6834',
               'hp_systems': '#1baf7a'}
TECH_LABELS = {'portable_ac': 'Portable AC', 'split_ac': 'Split AC',
               'hp_systems': 'Heat pump (indiv. + central)'}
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
    order = ['portable_ac', 'split_ac', 'hp_systems']
    piv = (t.groupby(['year', 'tech'])['dwelling_units'].sum()
             .unstack().reindex(columns=order).fillna(0) / 1000)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.stackplot(piv.index, [piv[c] for c in order],
                 colors=[TECH_COLORS[c] for c in order],
                 labels=[TECH_LABELS[c] for c in order],
                 edgecolor=SURFACE, linewidth=1.2)

    # direct labels at the right edge, centered in each 2050 band
    base = 0.0
    for c in order:
        v = piv[c].iloc[-1]
        ax.annotate(f'{TECH_LABELS[c]}  {v:.0f}k', (2050, base + v / 2),
                    xytext=(6, 0), textcoords='offset points',
                    color=TECH_COLORS[c], fontsize=9, fontweight='bold',
                    va='center')
        base += v

    ax.set_ylabel('dwellings with cooling (thousand)')
    ax.set_xlim(2010, 2050)
    ax.set_ylim(0, piv.sum(axis=1).max() * 1.06)

    top = piv.sum(axis=1).max() * 1.06
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, top * 0.98, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, top * 0.98, 'projection', color=MUTED, fontsize=8, va='top')

    ax.set_title('Installed cooling stock by technology (dwelling units)',
                 loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=9)
    fig.subplots_adjust(right=0.80)

    path = out / 'fig5_tech_stock.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
