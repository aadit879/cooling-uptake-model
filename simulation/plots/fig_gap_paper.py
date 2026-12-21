"""The gap: cost-optimal pathway vs the behavioural trajectory space.

Grey band  = the full behavioural scenario space (25 combinations, RCP4.5)
Bold line  = reference case: all parameters x2, market pace x2
Black dash = cost-optimal pathway (optimization, dwellings share)
Dots       = observed ownership

Both axes in DWELLINGS share - the optimization's building share is lower
and must not be mixed in.

Output: assets/fig_gap.png
Usage:  python fig_gap.py          (from presentation/eeg_seminar/)
"""
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# paper variant
ROOT = Path(__file__).resolve().parents[2]
SERIES = ROOT / 'simulation' / 'scenario_grid_yearly_series.csv'
OPT = (ROOT / 'optimization' / 'output' / '2026-09-18_production'
       / 'ICHEC_RCP45_none' / 'scenario_summary.csv')
OUT = ROOT / 'figures' / 'fig_gap.png'

BLUE, ORANGE, INK, MUTED = '#2166ac', '#e07a1f', '#1a1a1a', '#7a7f87'
OBSERVED = {2012: 1.8, 2020: 5.3, 2022: 7.8, 2024: 10.0}

sim = pd.read_csv(SERIES)
sim45 = sim[sim.climate == 'RCP45']

# behavioural space: min/max across all scenario/ramp combinations per year
band = sim.groupby('year').rate_pct.agg(['min', 'max']).reset_index()

# reference case
ref = sim45[(sim45.scenario == 'all x2') & (sim45.lambda_ramp == 2)]
ref85 = sim[(sim.scenario == 'all x2') & (sim.lambda_ramp == 2)
            & (sim.climate == 'RCP85')]

opt = pd.read_csv(OPT)
opt = opt[opt.year <= 2050]
OPT85 = (ROOT / 'optimization' / 'output' / '2026-09-18_production'
         / 'MOHC_RCP85_none' / 'scenario_summary.csv')
opt85 = pd.read_csv(OPT85)
opt85 = opt85[opt85.year <= 2050]

fig, ax = plt.subplots(figsize=(10.5, 6))
ax.fill_between(band.year, band['min'], band['max'], color=MUTED, alpha=0.18,
                label='explorative scenario space (50 cases)')
ax.plot(ref.year, ref.rate_pct, color='#5fa8a0', lw=3,
        label='explorative, RCP4.5')
ax.plot(ref85.year, ref85.rate_pct, color='#5fa8a0', lw=1.5, ls='--', alpha=0.7,
        label='explorative, RCP8.5')
ax.plot(opt.year, opt.adoption_pct_dwellings, color='#006699', lw=2.6, ls=(0, (6, 3)),
        label='normative, RCP4.5')
ax.plot(opt85.year, opt85.adoption_pct_dwellings, color='#006699', lw=1.5, ls='--',
        alpha=0.7, label='normative, RCP8.5')
ax.scatter(list(OBSERVED), list(OBSERVED.values()), s=48, color=INK, zorder=5,
           label='observed ownership')
ax.axvline(2025, color=MUTED, lw=0.9, ls=':')

ax.set_xlim(2010, 2051)
ax.set_ylim(0, 80)
ax.set_xlabel('year', fontsize=13)
ax.set_ylabel('dwellings with active cooling (%)', fontsize=13)
ax.grid(alpha=0.22)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.legend(fontsize=11, loc='upper left', frameon=False)
ax.tick_params(labelsize=12)
fig.tight_layout()
fig.savefig(OUT, dpi=180, bbox_inches='tight')
print('saved:', OUT)
