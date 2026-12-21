"""Figure 11: income gap in adoption over time.

Single line: high-income minus low-income adoption rate (building rates,
percentage points) - the equity gap in one picture.

Usage:  python plots/11_plot_income_gap.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig11_income_gap.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

BLUE = '#2a78d6'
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
    gap = 100 * (y.adoption_rate_high - y.adoption_rate_low)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(y.year, gap, color=BLUE, linewidth=2)

    i_peak = gap.idxmax()
    ax.annotate(f'peak {gap[i_peak]:.1f}pp ({int(y.year[i_peak])})',
                (y.year[i_peak], gap[i_peak]), xytext=(0, 8),
                textcoords='offset points', ha='center', color=INK,
                fontsize=9, fontweight='bold')
    ax.annotate(f'{gap.iloc[-1]:.1f}pp', (2050, gap.iloc[-1]),
                xytext=(4, 0), textcoords='offset points', color=BLUE,
                fontsize=9, fontweight='bold', va='center')

    top = gap.max() * 1.25
    ax.set_ylim(0, top)
    ax.set_xlim(2010, 2053)
    ax.set_ylabel('adoption gap high - low income (pp)')

    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, top * 0.97, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, top * 0.97, 'projection', color=MUTED, fontsize=8,
            va='top')

    ax.set_title('Income gap in cooling adoption (high minus low)',
                 loc='left', fontweight='bold')

    path = out / 'fig11_income_gap.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
