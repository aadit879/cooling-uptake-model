"""Technology composition of the installed stock over time, both models.

Normative: active dwellings per technology from adoption_results.csv.
Explorative: dwelling_units per technology from technology_results.csv
(the reference run).
Capacity variants merged; stacked areas in percent of the installed stock.
"""
import sys
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'figures' / 'fig_mix_transition.png'

TECH_COL = {'portable': '#c86a4a', 'split': '#4a7fb5',
            'heat pump': '#4f9e84', 'central': '#8a9aae'}
ORDER = ['portable', 'split', 'heat pump', 'central']

plt.rcParams.update({'font.family': 'sans-serif',
                     'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans']})

# ---- normative ----------------------------------------------------------
sys.path.insert(0, str(ROOT / 'optimization'))
from data.archetypes import ARCHETYPES
res = {a for a, v in ARCHETYPES.items() if v.get('is_residential', True)}
dpb = {a: v.get('dwellings_per_building', 1.0) for a, v in ARCHETYPES.items()}

d = pd.read_csv(ROOT / 'results' / 'optimum' / 'ICHEC_RCP45_none' / 'adoption_results.csv')
d = d[d.year <= 2050].copy()
d['arch'] = d.building_category.str.strip() + '_' + d.construction_period_start.astype(int).astype(str)
d = d[d.arch.isin(res)]
d['dw'] = d.buildings * d.active_pct / 100 * d.arch.map(dpb)
d['base'] = (d.technology.str.replace(r'_(ac_)?\d+$', '', regex=True)
             .map({'portable': 'portable', 'split': 'split',
                   'heat_pump': 'heat pump', 'central': 'central'}))
opt = d.groupby(['year', 'base']).dw.sum().unstack(fill_value=0)
opt = opt.div(opt.sum(axis=1), axis=0) * 100

# ---- explorative --------------------------------------------------------
e = pd.read_csv(ROOT / 'results' / 'adoption_moderate'
                 / 'technology_results.csv')
e = e[(e.year >= 2010) & (e.year <= 2050)].copy()
e['base'] = e.tech.map({'portable_ac': 'portable', 'split_ac': 'split',
                        'heat_pump': 'heat pump', 'central_cooling': 'central'})
sim = e.groupby(['year', 'base']).dwelling_units.sum().unstack(fill_value=0)
sim = sim.div(sim.sum(axis=1), axis=0) * 100

# ---- plot ---------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
for ax, data, title in ((axes[0], opt, 'normative'), (axes[1], sim, 'explorative')):
    cols = [t for t in ORDER if t in data.columns]
    ax.stackplot(data.index, [data[t] for t in cols],
                 colors=[TECH_COL[t] for t in cols], labels=cols, alpha=.92)
    ax.set_title(title, fontsize=13)
    ax.set_ylim(0, 100)
    ax.set_xlim(data.index.min(), 2050)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.tick_params(labelsize=11)
axes[0].set_ylabel('share of installed units (%)', fontsize=12)
axes[1].legend(fontsize=10.5, frameon=False, bbox_to_anchor=(1.02, 0.65),
               loc='upper left')
fig.tight_layout()
fig.savefig(OUT, dpi=180, bbox_inches='tight')
print('saved:', OUT)
for n, data in (('normative', opt), ('explorative', sim)):
    y0, y1 = data.index.min(), 2050
    print(n, 'portable', f'{data.loc[y0,"portable"]:.0f}% -> {data.loc[y1,"portable"]:.0f}%')
