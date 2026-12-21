"""Figure 20: cooling electricity demand over time.

Counterpart of the optimization's electricity_trajectories.png: one panel
per climate scenario, one line per passive package.

Electricity = 5RC thermal cooling demand of the served dwellings divided by
the technology COP (COPs taken from the optimization model; portables serve
one room only). Annual values in GWh; the optimization reports TWh per
5-year period.

Needs a batch run AFTER the electricity columns were added.

Usage:  python plots/20_plot_electricity.py [batch_dir]
PNG: <batch>/fig20_electricity.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

CLIMATES = [('ICHEC_RCP45', 'RCP4.5 (ICHEC)'), ('MOHC_RCP85', 'RCP8.5 (MOHC)')]
PACKAGES = [('', '-', '#0b0b0b', 'no passive'),
            ('_passive_low', '--', '#2a78d6', 'passive low'),
            ('_passive_high', ':', '#1baf7a', 'passive high')]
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
    cands = []
    for p in (SIM_DIR / 'output' / 'run_in').iterdir():
        if not p.is_dir() or len(scenario_dirs(p)) < 2:
            continue
        probe = pd.read_csv(scenario_dirs(p)[0] / 'sim_yearly_results.csv', nrows=1)
        if 'electricity_gwh' in probe.columns:
            cands.append(p)
    if not cands:
        sys.exit('no batch with electricity columns - rerun the scenarios first')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()

    fig, axes = plt.subplots(1, len(CLIMATES), figsize=(5.4 * len(CLIMATES), 4.4),
                             sharey=True)
    for ax, (climate, clabel) in zip(axes, CLIMATES):
        for suffix, ls, color, plabel in PACKAGES:
            f = batch / (climate + suffix) / 'sim_yearly_results.csv'
            if not f.exists():
                continue
            d = pd.read_csv(f)
            ax.plot(d.year, d.electricity_gwh, color=color, linestyle=ls,
                    linewidth=2, label=plabel if ax is axes[0] else None)
            if ax is axes[-1] or True:
                last = d.electricity_gwh.iloc[-1]
                ax.annotate(f'{last:.0f}', (d.year.iloc[-1], last), xytext=(3, 0),
                            textcoords='offset points', color=color, fontsize=9,
                            fontweight='bold', va='center')
        ax.set_title(clabel, loc='left', fontweight='bold')
        ax.set_xlabel('year')
        ax.set_xlim(2010, 2053)
        ax.set_ylim(bottom=0)
        ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')

    axes[0].set_ylabel('cooling electricity (GWh per year)')
    axes[0].legend(loc='upper left', fontsize=9)
    fig.suptitle('Cooling electricity: climate sets the level, '
                 'passive measures cut it', fontsize=12, x=0.01, ha='left',
                 fontweight='bold')
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    (batch / 'plots').mkdir(exist_ok=True)
    path = batch / 'plots' / 'fig20_electricity.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
