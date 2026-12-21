"""Figure 7: cooling stock by technology x ownership, 5-year steps.

Three panels (portable / split / heat pump); in each, stacked bars per
5-year step (2025-2050) split by ownership category. Dwelling units.

Usage:  python plots/7_plot_tech_by_ownership_5yr.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig7_tech_by_ownership_5yr.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# categorical palette (validated, light mode); same as fig 3
TENURE_COLORS = {'owner': '#2a78d6', 'private_renter': '#eb6834',
                 'social_housing': '#1baf7a'}
TENURE_LABELS = {'owner': 'owner-occupied', 'private_renter': 'private rental',
                 'social_housing': 'social & cooperative'}
TENURE_ORDER = ['owner', 'private_renter', 'social_housing']
# Display merge: heat_pump + central_cooling -> one HP-systems panel
TECH_ORDER = ['portable_ac', 'split_ac', 'hp_systems']
TECH_LABELS = {'portable_ac': 'Portable AC', 'split_ac': 'Split AC',
               'hp_systems': 'Heat pump (indiv. + central)'}
INK, MUTED, GRID, SURFACE = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb'
YEARS = [2025, 2030, 2035, 2040, 2045, 2050]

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
    sub = t[t.year.isin(YEARS)]

    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.9), sharey=True)
    for ax, tech in zip(axes, TECH_ORDER):
        d = sub[sub.tech == tech]
        piv = (d.groupby(['year', 'ownership'])['dwelling_units'].sum()
                 .unstack().reindex(index=YEARS, columns=TENURE_ORDER)
                 .fillna(0) / 1000)
        bottom = None
        for o in TENURE_ORDER:
            ax.bar(piv.index, piv[o], bottom=bottom, width=3.6,
                   color=TENURE_COLORS[o], label=TENURE_LABELS[o],
                   edgecolor=SURFACE, linewidth=1.2)
            bottom = piv[o] if bottom is None else bottom + piv[o]
        for yr in YEARS:
            ax.annotate(f'{piv.loc[yr].sum():.0f}', (yr, piv.loc[yr].sum()),
                        xytext=(0, 3), textcoords='offset points',
                        ha='center', color=MUTED, fontsize=7.5)
        ax.set_title(TECH_LABELS[tech], loc='left', fontsize=10,
                     fontweight='bold')
        ax.set_xticks(YEARS)
        ax.tick_params(axis='x', labelsize=8, rotation=45)
    axes[0].set_ylabel('dwelling units (thousand)')
    axes[0].legend(loc='upper left', fontsize=8)
    fig.suptitle('Cooling stock by technology and ownership (dwelling units)',
                 x=0.01, ha='left', fontweight='bold')
    fig.tight_layout(rect=(0, 0, 1, 0.93))

    path = out / 'fig7_tech_by_ownership_5yr.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
