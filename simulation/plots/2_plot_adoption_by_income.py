"""Figure 2: adoption rate by income group (building rates), 2010-2050.

Usage:  python plots/2_plot_adoption_by_income.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig2_adoption_by_income.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# ordered single-hue ramp (validated): light -> dark = low -> high income
INCOME_COLORS = {'low': '#86b6ef', 'mid': '#2a78d6', 'high': '#104281'}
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

    y = pd.read_csv(run_dir / 'sim_yearly_results.csv')

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for grp, label in [('low', 'low income'), ('mid', 'mid income'),
                       ('high', 'high income')]:
        c = INCOME_COLORS[grp]
        ax.plot(y.year, y[f'adoption_rate_{grp}'], color=c, linewidth=2,
                label=label)
        v = y.loc[y.year == 2050, f'adoption_rate_{grp}'].iloc[0]
        ax.annotate(f'{v:.0%}', (2050, v), xytext=(4, 0),
                    textcoords='offset points', color=c, fontsize=9,
                    fontweight='bold', va='center')

    ax.set_ylim(0, 0.44)
    ax.set_xlim(2010, 2053)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))

    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, 0.43, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, 0.43, 'projection', color=MUTED, fontsize=8, va='top')

    ax.set_title('Adoption rate by income group (buildings)',
                 loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=9)

    path = out / 'fig2_adoption_by_income.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
