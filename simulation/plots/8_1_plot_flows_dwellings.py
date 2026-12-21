"""Figure 8.1: yearly market flows in dwelling units.

Stacked bars per year: first-time = yearly increase of dwellings_adopted
(yearly file); replacement = total dwelling_bought (tech file) minus
first-time, clipped at 0 (rounding artifacts of +-1 dwelling).
Building-level version: 8_plot_flows.py

Usage:  python plots/8_1_plot_flows_dwellings.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig8_1_flows_dwellings.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

BLUE, ORANGE = '#2a78d6', '#eb6834'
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

    y = pd.read_csv(run_dir / 'sim_yearly_results.csv').set_index('year')
    t = pd.read_csv(run_dir / 'sim_tech_results.csv')

    # 2010 dropped: dwellings_adopted[2010] is the seeded initial stock,
    # not a purchase flow
    first = y['dwellings_adopted'].diff().iloc[1:]
    bought = t.groupby('year')['dwelling_bought'].sum().reindex(first.index)
    repl = (bought - first).clip(lower=0)
    first, repl = first / 1000, repl / 1000

    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.bar(first.index, first, color=BLUE,
           label='first-time adoptions', edgecolor=SURFACE, linewidth=0.8)
    ax.bar(repl.index, repl, bottom=first, color=ORANGE,
           label='replacement purchases', edgecolor=SURFACE, linewidth=0.8)

    ax.set_ylabel('dwelling units bought per year (thousand)')
    ax.set_xlim(2009, 2051)

    top = (first + repl).max() * 1.12
    ax.set_ylim(0, top)
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, top * 0.98, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, top * 0.98, 'projection', color=MUTED, fontsize=8,
            va='top')

    ax.set_title('Yearly purchases: first-time adopters vs replacements '
                 '(dwelling units)', loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=9)

    path = out / 'fig8_1_flows_dwellings.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
