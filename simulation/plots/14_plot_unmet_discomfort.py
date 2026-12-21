"""Figure 14: unmet cooling need (discomfort) under the six scenarios.

Degree-hours above 26 C per household per year (unmet_kh_total divided by
all dwellings) - the same unit the optimization model reports as
residual_kh_per_household, enabling direct model comparison.

Reads the newest scenario batch (output/run_in/<date>[-runN]/<SCENARIO>/).

Usage:  python plots/14_plot_unmet_discomfort.py
PNG written next to the batch: fig14_unmet_discomfort.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

BLUE, RED = '#2a78d6', '#c23b22'
INK, MUTED, GRID, SURFACE = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb'
SCENARIOS = [
    ('ICHEC_RCP45',              BLUE, '-',  'RCP4.5 (ICHEC)'),
    ('ICHEC_RCP45_passive_low',  BLUE, '--', 'RCP4.5 + passive low'),
    ('ICHEC_RCP45_passive_high', BLUE, ':',  'RCP4.5 + passive high'),
    ('MOHC_RCP85',               RED,  '-',  'RCP8.5 (MOHC)'),
    ('MOHC_RCP85_passive_low',   RED,  '--', 'RCP8.5 + passive low'),
    ('MOHC_RCP85_passive_high',  RED,  ':',  'RCP8.5 + passive high'),
]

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


def latest_batch():
    cands = []
    for p in (SIM_DIR / 'output' / 'run_in').iterdir():
        if p.is_dir() and all((p / s / 'sim_yearly_results.csv').exists()
                              for s, _, _, _ in SCENARIOS):
            # batch must carry the unmet_kh column
            probe = pd.read_csv(p / SCENARIOS[0][0] / 'sim_yearly_results.csv',
                                nrows=1)
            if 'unmet_kh_total' in probe.columns:
                cands.append(p)
    if not cands:
        sys.exit('no batch with unmet_kh found - rerun run_climate_scenarios.py')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    run_dir = latest_batch()
    fig, ax = plt.subplots(figsize=(7, 4.2))

    for scen, color, style, label in SCENARIOS:
        y = pd.read_csv(run_dir / scen / 'sim_yearly_results.csv')
        lw = 2 if style == '-' else 1.4
        per_hh = y.unmet_kh_total / y.dwellings_total
        ax.plot(y.year, per_hh, color=color, linewidth=lw,
                linestyle=style, label=label)

    ax.set_ylabel('degree-hours above 26 C\nper household per year')

    ax.set_xlim(2010, 2050)
    ax.set_ylim(bottom=0)
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.set_title('Summer heat still endured per household',
                 loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=8, ncol=2)

    (run_dir / 'plots').mkdir(exist_ok=True)
    path = run_dir / 'plots' / 'fig14_unmet_discomfort.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
