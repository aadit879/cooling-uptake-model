"""Figure 19: what decides the technology mix - income, not climate.

Left  - 2050 technology mix per income group (one climate scenario)
Right - 2050 technology mix per scenario (all four), for contrast

Message: the mix is socio-economically determined; climate and passive
measures change how many adopt, not what they buy. (Prices do not yet
enter the technology choice - see the Option B note in STATUS.md.)

Usage:  python plots/19_plot_tech_mix_by_income.py [batch_dir] [year]
PNG: <batch>/fig19_tech_mix_by_income.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

TECH_ORDER = ['portable_ac', 'split_ac', 'central_cooling', 'heat_pump']
TECH_LABEL = {'portable_ac': 'Portable AC', 'split_ac': 'Split AC',
              'central_cooling': 'Central cooling', 'heat_pump': 'Heat pump'}
TECH_COLOR = {'portable_ac': '#eda100', 'split_ac': '#2a78d6',
              'central_cooling': '#86b6ef', 'heat_pump': '#1baf7a'}
INCOMES = [('low', 'low\nincome'), ('mid', 'mid\nincome'), ('high', 'high\nincome')]
SCEN = [('ICHEC_RCP45', 'RCP4.5\nno passive'),
        ('ICHEC_RCP45_passive_high', 'RCP4.5\npassive'),
        ('MOHC_RCP85', 'RCP8.5\nno passive'),
        ('MOHC_RCP85_passive_high', 'RCP8.5\npassive')]
MAIN_SCEN = 'ICHEC_RCP45'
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
                  if p.is_dir() and (p / 'sim_tech_results.csv').exists())


def latest_batch():
    cands = [p for p in (SIM_DIR / 'output' / 'run_in').iterdir()
             if p.is_dir() and len(scenario_dirs(p)) >= 2]
    if not cands:
        sys.exit('no scenario batch found')
    return max(cands, key=lambda p: p.stat().st_mtime)


def shares(df, year, income=None):
    d = df[df.year == year]
    if income:
        d = d[d.income == income]
    s = d.groupby('tech').dwelling_units.sum().reindex(TECH_ORDER).fillna(0)
    return 100 * s / s.sum() if s.sum() else s


def stacked(ax, cols, labels, title):
    x = np.arange(len(cols))
    bottoms = np.zeros(len(cols))
    for tech in TECH_ORDER:
        vals = np.array([c[tech] for c in cols])
        ax.bar(x, vals, 0.62, bottom=bottoms, color=TECH_COLOR[tech],
               label=TECH_LABEL[tech])
        for xi, (v, b) in enumerate(zip(vals, bottoms)):
            if v > 6:
                ax.text(xi, b + v / 2, f'{v:.0f}%', ha='center', va='center',
                        fontsize=8.5, color='white', fontweight='bold')
        bottoms += vals
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylim(0, 100)
    ax.set_title(title, loc='left', fontweight='bold')


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()
    year = int(sys.argv[2]) if len(sys.argv) > 2 else 2050

    main_df = pd.read_csv(batch / MAIN_SCEN / 'sim_tech_results.csv')
    by_income = [shares(main_df, year, inc) for inc, _ in INCOMES]

    scen_present = [(s, lab) for s, lab in SCEN
                    if (batch / s / 'sim_tech_results.csv').exists()]
    by_scen = [shares(pd.read_csv(batch / s / 'sim_tech_results.csv'), year)
               for s, _ in scen_present]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.8),
                                 gridspec_kw={'width_ratios': [3, 4]})
    stacked(a1, by_income, [lab for _, lab in INCOMES],
            f'By income group ({year}, RCP4.5)')
    stacked(a2, by_scen, [lab for _, lab in scen_present],
            f'By scenario ({year})')
    a1.set_ylabel('share of installed cooling stock (%)')

    handles, labels = a1.get_legend_handles_labels()
    fig.legend(handles, labels, fontsize=9, ncol=4, loc='upper center',
               bbox_to_anchor=(0.5, 1.02))
    fig.suptitle('Technology choice is set by income, not by climate or '
                 'passive measures', fontsize=12, x=0.01, ha='left',
                 fontweight='bold', y=1.08)
    fig.tight_layout()
    (batch / 'plots').mkdir(exist_ok=True)
    path = batch / 'plots' / f'fig19_tech_mix_by_income_{year}.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
