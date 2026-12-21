"""Paper figure, results 4.1.1: calibrated diffusion path."""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams.update({
    'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'text.color': '#111111', 'axes.labelcolor': '#111111',
    'xtick.color': '#333333', 'ytick.color': '#333333',
    'xtick.labelsize': 15, 'ytick.labelsize': 15,
    'axes.labelsize': 16,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.spines.left': False,
    'axes.edgecolor': '#555555', 'axes.linewidth': 1.0,
    'ytick.left': False,
    'legend.fontsize': 14,
})

BLUE = '#0072B2'
ANCHORS = {2012: (1.8, None), 2020: (5.3, 0.28), 2022: (7.8, 0.30),
           2024: (10.0, 0.32)}


def main():
    batch = Path(sys.argv[1])
    y = pd.read_csv(batch / 'ICHEC_RCP45' / 'sim_yearly_results.csv')
    rate = 100 * y.dwelling_adoption_rate

    fig, ax = plt.subplots(figsize=(9.4, 5.2))
    ax.grid(color='#e6e6e6', lw=0.9)
    ax.set_axisbelow(True)

    ax.axvline(2025, color='#aaaaaa', lw=1.1, ls=(0, (4, 4)), zorder=1)
    ax.text(2024, 38.6, 'calibration', fontsize=14, color='#666666',
            ha='right', va='top')
    ax.text(2026, 38.6, 'projection', fontsize=14, color='#666666',
            ha='left', va='top')

    ax.plot(y.year, rate, color=BLUE, lw=3, solid_capstyle='round',
            label='simulation', zorder=3)

    ay = list(ANCHORS)
    av = [ANCHORS[k][0] for k in ay]
    er = [ANCHORS[k][1] or 0 for k in ay]
    ax.errorbar(ay, av, yerr=er, fmt='o', color='#D55E00', markersize=8.5,
                markeredgecolor='white', markeredgewidth=1.6,
                capsize=3, elinewidth=1.4, ls='none',
                label='observed household share', zorder=4)

    r50 = rate.iloc[-1]
    ax.plot(2050, r50, 'o', color=BLUE, markersize=8, zorder=5)
    ax.annotate(f'{r50:.1f} %', (2050, r50), xytext=(2049, r50 + 2.2),
                fontsize=16, fontweight='bold', color=BLUE,
                ha='right', va='bottom')

    ax.set_xlim(2010, 2050.6)
    ax.set_ylim(0, 40)
    ax.set_xticks(range(2010, 2051, 10))
    ax.set_ylabel('share of dwellings with active cooling (%)')
    ax.legend(loc='center left', frameon=False, bbox_to_anchor=(0.03, 0.72))

    out = batch / 'plots' / 'fig_paper_adoption_path.png'
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print('saved:', out)


if __name__ == '__main__':
    main()
