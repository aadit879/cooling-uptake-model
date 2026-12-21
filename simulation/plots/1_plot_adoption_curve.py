"""Figure 1: citywide dwelling adoption curve 2010-2050 + observed anchors.

Usage:  python plots/1_plot_adoption_curve.py [run_dir]
        run_dir defaults to the latest folder in output/run_in/.
PNG written to <run_dir>/plots/fig1_adoption_curve.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

# colors (validated palette, light mode)
BLUE = '#2a78d6'
INK, MUTED, GRID, SURFACE = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb'
OBSERVED = {2012: 0.018, 2020: 0.053, 2022: 0.078, 2024: 0.100}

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
    ax.plot(y.year, y.dwelling_adoption_rate, color=BLUE, linewidth=2,
            label='model (dwelling adoption rate)')
    ax.scatter(list(OBSERVED), list(OBSERVED.values()), color=INK, zorder=5,
               s=28, label='observed (household surveys)')

    r2050 = y.loc[y.year == 2050, 'dwelling_adoption_rate'].iloc[0]
    ax.annotate(f'{r2050:.0%}', (2050, r2050), xytext=(4, 0),
                textcoords='offset points', color=BLUE, fontsize=10,
                fontweight='bold', va='center')

    top = max(0.36, r2050 * 1.08)
    ax.set_ylim(0, top)
    ax.set_xlim(2010, 2053)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))

    # hindcast / projection divider
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, top * 0.97, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, top * 0.97, 'projection', color=MUTED, fontsize=8, va='top')

    ax.set_title('Vienna: share of dwellings with active cooling',
                 loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=9)

    path = out / 'fig1_adoption_curve.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
