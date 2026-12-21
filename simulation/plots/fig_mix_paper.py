"""R4: who gets cooling and which technology - optimization vs simulation.

Panel a: 2050 adoption rate by income class, cost optimal vs the
         behavioural reference case.
Panel b: 2050 technology mix of adopters by income class, both models,
         as stacked bars side by side.

Simulation side: output/detail_reference (reference case, seed 42).
Optimization side: 2026-09-18 production run, residential categories only
(SFH*, MFH*), dwellings weighted; capacity variants of a technology are
merged (split_ac_75 -> split).

Output: results/R4_equity_opt_vs_sim.png
Usage:  python fig_r4_equity.py        (from presentation/eeg_seminar/)
"""
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT
SIM = ROOT / 'simulation' / 'output' / 'detail_reference'
OPT = (ROOT / 'optimization' / 'output' / '2026-09-18_production'
       / 'ICHEC_RCP45_none')
OUT = ROOT / 'figures' / 'fig_mix.png'

INK, MUTED = '#1a1a1a', '#7a7f87'
OPT_C = '#006699'      # TU blue, cost optimal
SIM_C = '#5fa8a0'      # muted teal, behavioural
TECH_COL = {'portable': '#c86a4a', 'split': '#4a7fb5',
            'heat pump': '#4f9e84', 'central': '#8a9aae'}
INCOME = ['low', 'mid', 'high']

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'xtick.labelsize': 13, 'ytick.labelsize': 13, 'axes.labelsize': 14,
    'axes.spines.top': False, 'axes.spines.right': False,
    'legend.fontsize': 12,
})


def simplify(t):
    if t.startswith('portable'):
        return 'portable'
    if t.startswith('split'):
        return 'split'
    if t.startswith('heat_pump'):
        return 'heat pump'
    return 'central'


# ---- simulation reference -------------------------------------------------
y = pd.read_csv(SIM / 'sim_yearly_results.csv')
r = y[y.year == 2050].iloc[0]
sim_adopt = {inc: 100 * r[f'adoption_rate_{inc}'] for inc in INCOME}

t = pd.read_csv(SIM / 'sim_tech_results.csv')
t50 = t[t.year == 2050].copy()
t50['tech_s'] = t50.tech.map(simplify)
sim_mix = t50.groupby(['income', 'tech_s']).dwelling_units.sum().unstack(fill_value=0)
sim_mix = 100 * sim_mix.div(sim_mix.sum(axis=1), axis=0)

# ---- optimization ----------------------------------------------------------
s = pd.read_csv(OPT / 'scenario_summary.csv')
s50 = s[s.year == 2050].iloc[0]
opt_adopt = {inc: s50[f'adoption_pct_{inc}'] for inc in INCOME}

a = pd.read_csv(OPT / 'adoption_results.csv')
res = a[(a.year == 2050)
        & a.building_category.str.match('SFH|MFH')].copy()
res['tech_s'] = res.technology.map(simplify)
# dwellings per building by category: MFH large 42.6, MFH small 9.0, SFH 1.5
DW = {'MFH_2': 42.6, 'MFH_1': 9.0, 'SFH': 1.5}
res['dw_factor'] = res.building_category.str[:5].map(
    lambda c: DW['MFH_2'] if c.startswith('MFH_2')
    else (DW['MFH_1'] if c.startswith('MFH_1') else DW['SFH']))
res['dw_active'] = res.active_pct / 100 * res.buildings * res.dw_factor
opt_mix = res.groupby(['segment', 'tech_s']).dw_active.sum().unstack(fill_value=0)
opt_mix = 100 * opt_mix.div(opt_mix.sum(axis=1), axis=0)

# ---- figure ----------------------------------------------------------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.6),
                               gridspec_kw={'width_ratios': [1, 1.5]})

# panel a: adoption by income
x = np.arange(3)
w = 0.36
ax1.bar(x - w/2, [opt_adopt[i] for i in INCOME], w, color=OPT_C,
        label='normative')
ax1.bar(x + w/2, [sim_adopt[i] for i in INCOME], w, color=SIM_C,
        label='explorative')
for xi, inc in zip(x, INCOME):
    ax1.text(xi - w/2, opt_adopt[inc] + 1.5, f'{opt_adopt[inc]:.0f}',
             ha='center', fontsize=12, color=OPT_C)
    ax1.text(xi + w/2, sim_adopt[inc] + 1.5, f'{sim_adopt[inc]:.0f}',
             ha='center', fontsize=12, color=SIM_C)
ax1.set_xticks(x, ['low\nincome', 'mid\nincome', 'high\nincome'])
ax1.set_ylabel('dwellings with cooling 2050 (%)')
ax1.set_ylim(0, 105)
ax1.set_title('a   who gets cooling', loc='left', fontsize=14,
              fontweight='bold')
ax1.legend(frameon=False, loc='upper left')
ax1.grid(axis='y', alpha=0.2)

# panel b: tech mix, grouped stacked bars
order = ['portable', 'split', 'heat pump', 'central']
xx = np.arange(3)
for off, (mix, lab) in ((-w/2, (opt_mix, 'norm')), (w/2, (sim_mix, 'expl'))):
    bottom = np.zeros(3)
    for tech in order:
        vals = np.array([mix.loc[i, tech] if (i in mix.index and tech in mix.columns)
                         else 0.0 for i in INCOME])
        ax2.bar(xx + off, vals, w, bottom=bottom, color=TECH_COL[tech],
                alpha=1.0,
                edgecolor='white', linewidth=0.6)
        bottom += vals
for xi in xx:
    ax2.text(xi - w/2, 103, 'norm', ha='center', fontsize=11, color=MUTED)
    ax2.text(xi + w/2, 103, 'expl', ha='center', fontsize=11, color=MUTED)
ax2.set_xticks(xx, ['low\nincome', 'mid\nincome', 'high\nincome'])
ax2.set_ylabel('share of adopters 2050 (%)')
ax2.set_ylim(0, 112)
ax2.set_title('b   which technology', loc='left', fontsize=14,
              fontweight='bold')
handles = [plt.Rectangle((0, 0), 1, 1, color=TECH_COL[t]) for t in order]
ax2.legend(handles, order, frameon=False, loc='center left',
           bbox_to_anchor=(1.01, 0.5))
ax2.grid(axis='y', alpha=0.2)

fig.suptitle('', fontsize=15,
             y=1.0)
fig.tight_layout()
fig.savefig(OUT, dpi=180, bbox_inches='tight')
print('saved:', OUT)
