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
SERIES = ROOT / 'results' / 'behavioural_range.csv'
OPT = (ROOT / 'results' / 'optimum'
       / 'ICHEC_RCP45_none' / 'scenario_summary.csv')
OUT = ROOT / 'figures' / 'fig_gap.png'

BLUE, ORANGE, INK, MUTED = '#2166ac', '#e07a1f', '#1a1a1a', '#7a7f87'
OBSERVED = {2012: 1.8, 2020: 5.3, 2022: 7.8, 2024: 10.0}

# The reference paths are the seed means of the two adoption runs.
def _reference(folder):
    f = ROOT / 'results' / folder / 'yearly_results.csv'
    if not f.exists():
        return None
    d = pd.read_csv(f)
    rate = ('dwelling_adoption_rate' if 'dwelling_adoption_rate' in d.columns
            else 'adoption_rate')
    return pd.DataFrame({'year': d.year, 'rate_pct': 100 * d[rate]})


ref = _reference('adoption_moderate')
ref85 = _reference('adoption_hot')
if ref is None:
    raise SystemExit('No adoption results found. Run: python run.py adoption')

# The band needs the scenario grid from `run.py range`. Without it the figure
# is drawn without the band.
sim = pd.read_csv(SERIES) if SERIES.exists() else None
if sim is None:
    print('no behavioural range found, drawing the figure without the band')
band = (sim.groupby('year').rate_pct.agg(['min', 'max']).reset_index()
        if sim is not None else None)

opt = pd.read_csv(OPT)
opt = opt[opt.year <= 2050]
OPT85 = (ROOT / 'results' / 'optimum'
         / 'MOHC_RCP85_none' / 'scenario_summary.csv')
opt85 = pd.read_csv(OPT85) if OPT85.exists() else None
if opt85 is not None:
    opt85 = opt85[opt85.year <= 2050]

fig, ax = plt.subplots(figsize=(10.5, 6))
if band is not None:
    ax.fill_between(band.year, band['min'], band['max'], color=MUTED,
                    alpha=0.18,
                    label='explorative scenario space (50 cases)')
ax.plot(ref.year, ref.rate_pct, color='#5fa8a0', lw=3,
        label='explorative, RCP4.5')
if ref85 is not None:
    ax.plot(ref85.year, ref85.rate_pct, color='#5fa8a0', lw=1.5, ls='--',
            alpha=0.7, label='explorative, RCP8.5')
ax.plot(opt.year, opt.adoption_pct_dwellings, color='#006699', lw=2.6, ls=(0, (6, 3)),
        label='normative, RCP4.5')
if opt85 is not None:
    ax.plot(opt85.year, opt85.adoption_pct_dwellings, color='#006699',
            lw=1.5, ls='--', alpha=0.7, label='normative, RCP8.5')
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
