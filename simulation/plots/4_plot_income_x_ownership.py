"""Figure 4: dwellings with cooling by ownership x income, 2024 vs 2050.

Stacked bars: one bar per ownership category, stacked by income group,
side-by-side panels for 2024 and 2050. Absolute dwelling units (adopters
only - per-cell totals are not in the outputs, so no rates here).

Usage:  python plots/4_plot_income_x_ownership.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig4_income_x_ownership.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# ordered single-hue ramp (validated): light -> dark = low -> high income
INCOME_COLORS = {'low': '#86b6ef', 'mid': '#2a78d6', 'high': '#104281'}
INCOME_ORDER = ['low', 'mid', 'high']
TENURE_ORDER = ['owner', 'private_renter', 'social_housing']
TENURE_LABELS = {'owner': 'owner-\noccupied',
                 'private_renter': 'private\nrental',
                 'social_housing': 'social\nhousing'}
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
    tech_col = 'tech' if 'tech' in t.columns else 'technology'
    t = t.rename(columns={tech_col: 'tech'})

    fig, axes = plt.subplots(1, 2, figsize=(8.5, 4.2), sharey=True)
    for ax, year in zip(axes, [2024, 2050]):
        d = t[t.year == year]
        piv = (d.groupby(['ownership', 'income'])['dwelling_units'].sum()
                 .unstack().reindex(index=TENURE_ORDER, columns=INCOME_ORDER)
                 .fillna(0) / 1000)
        bottom = None
        for inc in INCOME_ORDER:
            vals = piv[inc]
            ax.bar([TENURE_LABELS[o] for o in TENURE_ORDER], vals,
                   bottom=bottom, color=INCOME_COLORS[inc],
                   label=f'{inc} income', width=0.62,
                   edgecolor=SURFACE, linewidth=1.5)
            bottom = vals if bottom is None else bottom + vals
        for i, o in enumerate(TENURE_ORDER):
            ax.annotate(f'{piv.loc[o].sum():.0f}k', (i, piv.loc[o].sum()),
                        xytext=(0, 4), textcoords='offset points',
                        ha='center', color=INK, fontsize=9, fontweight='bold')
        ax.set_title(str(year), loc='left', fontweight='bold')
        ax.tick_params(axis='x', labelsize=9)
    axes[0].set_ylabel('dwellings with cooling (thousand)')
    axes[0].legend(loc='upper left', fontsize=9)
    fig.suptitle('Dwellings with cooling by ownership and income',
                 x=0.01, ha='left', fontweight='bold')
    fig.tight_layout(rect=(0, 0, 1, 0.93))

    path = out / 'fig4_income_x_ownership.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
