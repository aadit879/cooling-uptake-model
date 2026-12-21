"""Figure 13: adoption curve under the two working climate scenarios
(ICHEC RCP4.5 vs MOHC RCP8.5, hot days from the 5RC weather series).

Reads the newest output/run_in/<date>/<SCENARIO>/ folders produced by
run_climate_scenarios.py. Shared hindcast; divergence from 2025.

Usage:  python plots/13_plot_adoption_scenarios.py
PNG written to output/run_in/<date>/fig13_adoption_scenarios.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

BLUE, RED = '#2a78d6', '#c23b22'
INK, MUTED, GRID, SURFACE = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb'
OBSERVED = {2012: 0.018, 2020: 0.053, 2022: 0.078, 2024: 0.100}
# (folder, color, linestyle, label); passive variants dashed/dotted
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


def latest_run_dir():
    """Newest dated folder that contains all scenario subfolders."""
    cands = []
    for p in (SIM_DIR / 'output' / 'run_in').iterdir():
        if p.is_dir() and all((p / s / 'sim_yearly_results.csv').exists()
                              for s, _, _, _ in SCENARIOS):
            cands.append(p)
    if not cands:
        sys.exit('no scenario run found - run run_climate_scenarios.py first')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    run_dir = latest_run_dir()
    fig, ax = plt.subplots(figsize=(7, 4.2))

    tops = []
    for scen, color, style, label in SCENARIOS:
        y = pd.read_csv(run_dir / scen / 'sim_yearly_results.csv')
        lw = 2 if style == '-' else 1.4
        ax.plot(y.year, y.dwelling_adoption_rate, color=color, linewidth=lw,
                linestyle=style, label=label)
        r2050 = y.loc[y.year == 2050, 'dwelling_adoption_rate'].iloc[0]
        tops.append(r2050)
        if style == '-':
            ax.annotate(f'{r2050:.0%}', (2050, r2050), xytext=(4, 0),
                        textcoords='offset points', color=color, fontsize=10,
                        fontweight='bold', va='center')

    ax.scatter(list(OBSERVED), list(OBSERVED.values()), color=INK, zorder=5,
               s=28, label='observed (household surveys)')

    top = max(tops) * 1.10
    ax.set_ylim(0, top)
    ax.set_xlim(2010, 2053)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax.text(2024.4, top * 0.97, 'hindcast', color=MUTED, fontsize=8,
            va='top', ha='right')
    ax.text(2025.6, top * 0.97, 'projection', color=MUTED, fontsize=8, va='top')

    ax.set_ylabel('share of dwellings with active cooling')
    ax.set_title('Vienna cooling adoption under two climate scenarios',
                 loc='left', fontweight='bold')
    ax.legend(loc='upper left', fontsize=8, ncol=2)

    (run_dir / 'plots').mkdir(exist_ok=True)
    path = run_dir / 'plots' / 'fig13_adoption_scenarios.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
