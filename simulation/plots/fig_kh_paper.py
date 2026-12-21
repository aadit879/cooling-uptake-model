"""4.3 figure: endured heat by income, normative and explorative, both climates.

Two panels, same y axis: left RCP4.5, right RCP8.5.
Solid = explorative (15-seed ensemble mean), dashed = normative.
Values are overheating degree hours above 26 C indoors per dwelling and
year, averaged over all dwellings with and without cooling.
"""
import glob
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'figures' / 'fig_kh.png'

COL = {'low': '#c0392b', 'mid': '#6b7280', 'high': '#006699'}
LAB = {'low': 'low income', 'mid': 'mid income', 'high': 'high income'}

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'xtick.labelsize': 12, 'ytick.labelsize': 12, 'axes.labelsize': 13,
    'axes.spines.top': False, 'axes.spines.right': False,
})


def ensemble(folder):
    fs = sorted(glob.glob(str(ROOT / 'simulation' / 'output' / folder
                              / 'seed_*' / 'sim_yearly_results.csv')))
    d = pd.concat([pd.read_csv(f) for f in fs])
    d = d[(d.year >= 2025) & (d.year <= 2050)]
    return d.groupby('year').mean(numeric_only=True).reset_index()


def opt(scn):
    d = pd.read_csv(ROOT / 'optimization' / 'output' / '2026-09-18_production'
                    / scn / 'scenario_summary.csv')
    return d[d.year <= 2050]


# without any cooling: stock and dwelling weighted no-cooling overheating,
# linear between the 5RC climate points (2025 and 2050)
NOCOOL = {'RCP4.5': (6594, 8392), 'RCP8.5': (6594, 12659)}

PANELS = [
    ('RCP4.5', ensemble('ensemble'), opt('ICHEC_RCP45_none')),
    ('RCP8.5', ensemble('ensemble_rcp85'), opt('MOHC_RCP85_none')),
]

fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), sharey=True)
for ax, (title, sim, o) in zip(axes, PANELS):
    for inc in ('low', 'mid', 'high'):
        ax.plot(sim.year, sim[f'residual_kh_{inc}'] / 1000, color=COL[inc], lw=2.6)
        ax.plot(o.year, o[f'residual_kh_{inc}'] / 1000, color=COL[inc],
                lw=1.9, ls=(0, (5, 3)), alpha=0.85)
    k0, k1 = NOCOOL[title]
    ax.plot([2025, 2050], [k0 / 1000, k1 / 1000], color='#1a1a1a', lw=1.8,
            ls=(0, (1.5, 1.8)))
    ax.set_title(title, fontsize=13)
    ax.set_xlim(2025, 2050)
    ax.set_ylim(0, 13.5)
    ax.set_xlabel('year')
    ax.grid(alpha=0.22)

axes[0].set_ylabel('endured heat (1,000 Kh per dwelling and year)')

handles = ([plt.Line2D([], [], color=COL[i], lw=3, label=LAB[i])
            for i in ('low', 'mid', 'high')]
           + [plt.Line2D([], [], color='#444444', lw=2.6, label='explorative'),
              plt.Line2D([], [], color='#444444', lw=1.9, ls=(0, (5, 3)),
                         label='normative'),
              plt.Line2D([], [], color='#1a1a1a', lw=1.8, ls=(0, (1.5, 1.8)),
                         label='without cooling')])
axes[0].legend(handles=handles, frameon=False, loc='lower left', fontsize=11)

fig.tight_layout()
fig.savefig(OUT, dpi=180, bbox_inches='tight')
print('saved:', OUT)
