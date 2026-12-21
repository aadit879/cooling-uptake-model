"""Figure 16: how much passive measures reduce unmet cooling discomfort.

Left panel  - degree-hours above 26 C per household per year (same unit as
              the optimization's residual_kh_per_household): baseline vs
              passive_high per climate,
              gap shaded = discomfort avoided by passive measures.
Right panel - reduction vs the no-passive baseline (%) in 2030/2040/2050,
              both packages x both climates.

Reads the newest scenario batch (output/run_in/<date>[-runN]/<SCENARIO>/).

Usage:  python plots/16_plot_passive_savings.py [batch_dir]
PNG written to the batch folder: fig16_passive_savings.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

CLIMATES = [('ICHEC_RCP45', '#2a78d6', 'RCP4.5'),
            ('MOHC_RCP85', '#c23b22', 'RCP8.5')]
PACKAGES = [('_passive_low', 'passive low', 0.55),
            ('_passive_high', 'passive high', 1.0)]
YEARS = [2030, 2040, 2050]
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
             if p.is_dir() and len(scenario_dirs(p)) >= 4]
    if not cands:
        sys.exit('no scenario batch found')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()

    def series(name):
        f = batch / name / 'sim_yearly_results.csv'
        if not f.exists():
            sys.exit(f'missing scenario folder: {name}')
        d = pd.read_csv(f).set_index('year')
        return d.unmet_kh_total / d.dwellings_total   # Kh per household/yr

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))

    # --- left: trajectories with the avoided-discomfort gap -----------------
    for scen, color, label in CLIMATES:
        base, high = series(scen), series(scen + '_passive_high')
        ax1.plot(base.index, base, color=color, linewidth=2,
                 label=f'{label}, no passive')
        ax1.plot(high.index, high, color=color, linewidth=1.4, linestyle=':',
                 label=f'{label}, passive high')
        ax1.fill_between(base.index, high, base, color=color, alpha=0.18,
                         linewidth=0)
        saved = base[2050] - high[2050]
        ax1.annotate(f'-{saved:,.0f} Kh', (2050, (base[2050] + high[2050]) / 2),
                     xytext=(-6, 0), textcoords='offset points', color=color,
                     fontsize=9, fontweight='bold', va='center', ha='right')

    ax1.set_ylabel('degree-hours above 26 C\nper household per year')
    ax1.set_xlim(2010, 2050)
    ax1.set_ylim(bottom=0)
    ax1.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax1.set_title('Discomfort avoided by passive measures',
                  loc='left', fontweight='bold')
    ax1.legend(loc='upper left', fontsize=8)

    # --- right: % reduction vs no-passive baseline --------------------------
    x = np.arange(len(YEARS))
    width = 0.2
    for i, (scen, color, clabel) in enumerate(CLIMATES):
        base = series(scen)
        for j, (suffix, plabel, alpha) in enumerate(PACKAGES):
            red = [(1 - series(scen + suffix)[y] / base[y]) * 100 for y in YEARS]
            pos = x + (i * len(PACKAGES) + j - 1.5) * width
            ax2.bar(pos, red, width * 0.9, color=color, alpha=alpha,
                    label=f'{clabel}, {plabel}')
            for p, v in zip(pos, red):
                ax2.annotate(f'{v:.0f}%', (p, v), xytext=(0, 2),
                             textcoords='offset points', ha='center',
                             fontsize=8, color=INK)

    ax2.set_xticks(x)
    ax2.set_xticklabels(YEARS)
    ax2.set_ylabel('reduction of unmet discomfort vs no passive (%)')
    ax2.set_title('Size of the effect', loc='left', fontweight='bold')
    ax2.legend(loc='upper left', fontsize=8)

    fig.tight_layout()
    (batch / 'plots').mkdir(exist_ok=True)
    path = batch / 'plots' / 'fig16_passive_savings.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
