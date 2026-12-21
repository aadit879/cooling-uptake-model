"""Figure 10: climate driver - hot days vs adoption, two stacked panels.

Top: citywide hot days per year as used by the model (building-weighted
tract mean; observed Hohe Warte pattern until 2025, RCP projection after),
plus the 3-year heat-memory mean the attitude actually responds to.
Bottom: dwelling adoption rate. Shared x-axis, no dual axis.

Usage:  python plots/10_plot_climate_driver.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig10_climate_driver.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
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

    y = pd.read_csv(run_dir / 'sim_yearly_results.csv')
    z = pd.read_csv(run_dir / 'sim_zsp_results.csv')

    # citywide hot days = building-weighted mean over tracts, per year
    z['w'] = z['hot_days'] * z['total_buildings']
    hot = (z.groupby('year').apply(lambda d: d['w'].sum() / d['total_buildings'].sum(),
                                   include_groups=False))
    heat_memory = hot.rolling(3, min_periods=1).mean()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7, 5.6), sharex=True,
                                   height_ratios=[1, 1.2])

    ax1.bar(hot.index, hot.values, color='#9ec5f4', edgecolor=SURFACE,
            linewidth=0.6, label='hot days (year)')
    ax1.plot(heat_memory.index, heat_memory.values, color=ORANGE, linewidth=2,
             label='3-year mean (heat memory)')
    ax1.set_ylabel('hot days (≥30°C)')
    ax1.legend(loc='upper left', fontsize=8)
    ax1.set_title('Heat exposure driving attitude', loc='left', fontsize=10,
                  fontweight='bold')

    ax2.plot(y.year, y.dwelling_adoption_rate, color=BLUE, linewidth=2)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax2.set_ylim(0, 0.36)
    ax2.set_title('Dwelling adoption rate', loc='left', fontsize=10,
                  fontweight='bold')

    for ax in (ax1, ax2):
        ax.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax1.text(2024.4, ax1.get_ylim()[1] * 0.95, 'hindcast', color=MUTED,
             fontsize=8, va='top', ha='right')
    ax1.text(2025.6, ax1.get_ylim()[1] * 0.95, 'projection', color=MUTED,
             fontsize=8, va='top')

    ax2.set_xlim(2010, 2050)
    fig.suptitle('Climate driver: hot days and cooling adoption', x=0.01,
                 ha='left', fontweight='bold')
    fig.tight_layout(rect=(0, 0, 1, 0.95))

    path = out / 'fig10_climate_driver.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
