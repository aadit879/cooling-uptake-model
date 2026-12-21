"""Figure 15: adoption by income group, with a scenario band.

One line per income group (low / mid / high) = midpoint across scenarios,
shaded band = full range across the six scenarios (climate x passive).

Reads the newest scenario batch (output/run_in/<date>[-runN]/<SCENARIO>/).

Usage:  python plots/15_plot_income_band.py [batch_dir]
PNG written to the batch folder: fig15_income_band.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

INCOME = [('adoption_rate_low', '#86b6ef', 'low income'),
          ('adoption_rate_mid', '#2a78d6', 'mid income'),
          ('adoption_rate_high', '#104281', 'high income')]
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
                  if p.is_dir() and (p / 'sim_yearly_results.csv').exists())


def latest_batch():
    cands = [p for p in (SIM_DIR / 'output' / 'run_in').iterdir()
             if p.is_dir() and len(scenario_dirs(p)) >= 2]
    if not cands:
        sys.exit('no scenario batch found')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()
    scens = scenario_dirs(batch)
    data = {s.name: pd.read_csv(s / 'sim_yearly_results.csv') for s in scens}
    years = next(iter(data.values())).year

    fig, ax = plt.subplots(figsize=(7, 4.2))
    for col, color, label in INCOME:
        stacked = pd.concat([d.set_index('year')[col] for d in data.values()],
                            axis=1)
        lo, hi = stacked.min(axis=1), stacked.max(axis=1)
        mid = (lo + hi) / 2
        ax.fill_between(lo.index, lo, hi, color=color, alpha=0.25, linewidth=0)
        ax.plot(mid.index, mid, color=color, linewidth=2, label=label)
        ax.annotate(f'{mid.iloc[-1]:.0%}', (mid.index[-1], mid.iloc[-1]),
                    xytext=(4, 0), textcoords='offset points', color=color,
                    fontsize=10, fontweight='bold', va='center')

    ax.set_ylabel('share of buildings with active cooling')
    ax.set_xlim(2010, 2053)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.set_title('Adoption by income group (band = scenario range)',
                 loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=9)

    (batch / 'plots').mkdir(exist_ok=True)
    path = batch / 'plots' / 'fig15_income_band.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}  ({len(scens)} scenarios)')


if __name__ == '__main__':
    main()
