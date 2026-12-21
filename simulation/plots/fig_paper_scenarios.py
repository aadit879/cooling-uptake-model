"""Paper figure, results 4.1.2: scenario response, two panels."""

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
    'legend.fontsize': 13.5,
})

SCENARIOS = [
    ('MOHC_RCP85',               'RCP8.5',              '#D55E00', '-'),
    ('MOHC_RCP85_passive_low',   'RCP8.5 passive low',  '#D55E00', '--'),
    ('MOHC_RCP85_passive_high',  'RCP8.5 passive high', '#D55E00', ':'),
    ('ICHEC_RCP45',              'RCP4.5',              '#0072B2', '-'),
    ('ICHEC_RCP45_passive_low',  'RCP4.5 passive low',  '#0072B2', '--'),
    ('ICHEC_RCP45_passive_high', 'RCP4.5 passive high', '#0072B2', ':'),
]


def main():
    batch = Path(sys.argv[1])
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))

    for key, label, color, ls in SCENARIOS:
        y = pd.read_csv(batch / key / 'sim_yearly_results.csv')
        axes[0].plot(y.year, 100 * y.dwelling_adoption_rate,
                     color=color, ls=ls, lw=2.2, label=label)
        axes[1].plot(y.year, y.unmet_kh_total / y.dwellings_total / 1000,
                     color=color, ls=ls, lw=2.2)

    axes[0].set_ylabel('dwellings with active cooling (%)')
    axes[0].set_ylim(0, 40)
    axes[1].set_ylabel('endured heat (1,000 Kh per dwelling)')
    axes[1].set_ylim(0, 10)

    for ax, tag in zip(axes, ['a', 'b']):
        ax.set_xlim(2010, 2050)
        ax.set_xticks(range(2010, 2051, 10))
        ax.grid(color='#e6e6e6', lw=0.9)
        ax.set_axisbelow(True)
        ax.text(-0.04, 1.05, tag, transform=ax.transAxes, fontsize=19,
                fontweight='bold', va='bottom')
    axes[0].legend(loc='upper left', frameon=False,
                   handlelength=1.5, labelspacing=0.4)

    out = batch / 'plots' / 'fig_paper_scenarios.png'
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print('saved:', out)


if __name__ == '__main__':
    main()
