"""Paper figure, results 4.1.3: equity and technology, two panels.

Panel a: adoption rate by income band over time (converging).
Panel b: technology mix of adopters in 2050 by income band (diverging).

Usage:  python plots/fig_paper_equity.py [batch_dir]
"""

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

INCOME = [('low', 'low income', '#D55E00'),
          ('mid', 'mid income', '#555555'),
          ('high', 'high income', '#0072B2')]
TECH = [('portable_ac', 'portable', '#D55E00'),
        ('split_ac', 'split', '#0072B2'),
        ('heat_pump', 'heat pump', '#009E73'),
        ('central_cooling', 'central', '#bbbbbb')]


def main():
    batch = Path(sys.argv[1])
    y = pd.read_csv(batch / 'ICHEC_RCP45' / 'sim_yearly_results.csv')
    t = pd.read_csv(batch / 'ICHEC_RCP45' / 'sim_tech_results.csv')

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2),
                             gridspec_kw={'width_ratios': [1.35, 1]})

    for key, label, color in INCOME:
        axes[0].plot(y.year, 100 * y[f'adoption_rate_{key}'],
                     color=color, lw=2.4, label=label)
    axes[0].set_ylabel('dwellings with active cooling (%)')
    axes[0].set_ylim(0, 40)
    axes[0].set_xlim(2010, 2050)
    axes[0].set_xticks(range(2010, 2051, 10))
    axes[0].legend(loc='upper left', frameon=False)

    d = (t[t.year == 2050].groupby(['income', 'tech'])
         .dwelling_units.sum().unstack().fillna(0))
    pct = 100 * d.div(d.sum(axis=1), axis=0)
    pct = pct.loc[['low', 'mid', 'high']]
    bottom = pd.Series(0.0, index=pct.index)
    for key, label, color in TECH:
        axes[1].bar(range(3), pct[key], bottom=bottom, width=0.62,
                    color=color, label=label)
        bottom += pct[key]
    axes[1].set_xticks(range(3))
    axes[1].set_xticklabels(['low income', 'mid income', 'high income'])
    axes[1].set_ylabel('share of adopters in 2050 (%)')
    axes[1].set_ylim(0, 100)
    axes[1].legend(loc='center left', bbox_to_anchor=(1.01, 0.5),
                   frameon=False)

    for ax, tag in zip(axes, ['a', 'b']):
        ax.grid(axis='y', color='#e6e6e6', lw=0.9)
        ax.set_axisbelow(True)
        ax.text(-0.06, 1.05, tag, transform=ax.transAxes, fontsize=19,
                fontweight='bold', va='bottom')
    axes[0].grid(color='#e6e6e6', lw=0.9)

    out = batch / 'plots' / 'fig_paper_equity.png'
    fig.tight_layout()
    fig.savefig(out, dpi=300, bbox_inches='tight')
    print('saved:', out)


if __name__ == '__main__':
    main()
