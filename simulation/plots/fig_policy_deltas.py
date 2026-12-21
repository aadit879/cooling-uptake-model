"""Paper figure 4.1.5: relief maps.

Panel a: endured heat avoided by market adoption (no adoption vs baseline),
ensemble mean of 15 runs. Panel b: additional relief of the targeted
programme against the baseline, programme tracts only.
"""

import os
from pathlib import Path

import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams.update({
    'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'text.color': '#111111',
})

SIM = Path(__file__).parent.parent
ROOT = Path(__file__).resolve().parents[2]
# Tract heat risk classes, see docs/INPUT_SCHEMA.md.
# Override the location with the HEAT_RISK_FILE environment variable.
RISK = Path(os.environ.get(
    'HEAT_RISK_FILE',
    SIM.parent / 'Data' / 'Socio_economic data' / 'heat_risk.gpkg'))


def _seed_numbers():
    """Seed numbers present in the reference run."""
    base = ROOT / 'results' / 'adoption_moderate'
    return sorted(int(p.name.split('_')[1])
                  for p in base.glob('seed_*'))


def main():
    risk = gpd.read_file(RISK)[['ZGEB_ID', 'HRI_Ave_RC', 'geometry']]
    risk['ZGEB_ID'] = risk.ZGEB_ID.astype(str)

    frames = []
    for i in _seed_numbers():
        z = pd.read_csv(ROOT / f'results/adoption_moderate/seed_{i}/tract_results.csv', dtype={'zsp_id': str})
        frames.append(z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total',
                                         'dwellings_adopted', 'stock_portable_ac',
                                         'stock_split_ac', 'stock_heat_pump',
                                         'stock_central_cooling']])
    g = pd.concat(frames).groupby('zsp_id').mean()
    stock = g[['stock_portable_ac', 'stock_split_ac', 'stock_heat_pump',
               'stock_central_cooling']].sum(axis=1)
    P = g.dwellings_adopted * (g.stock_portable_ac / stock.clip(lower=1e-9)).fillna(0)
    U = g.dwellings_total - g.dwellings_adopted
    base = g.unmet_kh / g.dwellings_total
    noadopt = g.unmet_kh / (U + 0.5 * P).clip(lower=1e-9)
    market_relief = (noadopt - base) / 1000

    def policy_kh(pol):
        frames = []
        for f in sorted((ROOT / f'results/policies/{pol}').glob('seed_*')):
            z = pd.read_csv(f / 'tract_results.csv', dtype={'zsp_id': str})
            frames.append(z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total']])
        g = pd.concat(frames).groupby('zsp_id').mean()
        return g.unmet_kh / g.dwellings_total

    frames = []
    for f in sorted((ROOT / 'results/policies/targeted_programme').glob('seed_*')):
        z = pd.read_csv(f / 'tract_results.csv', dtype={'zsp_id': str})
        frames.append(z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total']])
    gp = pd.concat(frames).groupby('zsp_id').mean()
    frames = []
    for i in _seed_numbers():
        z = pd.read_csv(ROOT / f'results/adoption_moderate/seed_{i}/tract_results.csv', dtype={'zsp_id': str})
        frames.append(z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total']])
    g5 = pd.concat(frames).groupby('zsp_id').mean()
    targeted_relief = ((g5.unmet_kh / g5.dwellings_total)
                       - (gp.unmet_kh / gp.dwellings_total)) / 1000
    belt_ids = set(risk.loc[risk.HRI_Ave_RC >= 4, 'ZGEB_ID'])

    combined_relief = ((g5.unmet_kh / g5.dwellings_total)
                       - policy_kh('combined_programme')) / 1000

    fig, axes = plt.subplots(1, 2, figsize=(17, 7.4))

    mc = risk[['ZGEB_ID', 'geometry']].copy()
    mc['v'] = mc.ZGEB_ID.map(combined_relief)
    mc.plot(column='v', cmap='YlGnBu', vmin=0, vmax=1.2, ax=axes[0], legend=True,
            legend_kwds={'shrink': 0.55, 'orientation': 'horizontal', 'pad': 0.01,
                         'label': 'additional relief (1,000 Kh per dwelling)'},
            missing_kwds={'color': '#eeeeec'}, linewidth=0.15, edgecolor='white')
    axes[0].set_title('additional relief of the combined programme',
                      fontsize=14.5, loc='left')

    m2 = risk[['ZGEB_ID', 'geometry']].copy()
    m2['v'] = m2.ZGEB_ID.map(targeted_relief)
    m2.loc[~m2.ZGEB_ID.isin(belt_ids), 'v'] = float('nan')
    m2.plot(color='#f0efed', ax=axes[1], linewidth=0.15, edgecolor='#ffffff')
    m2.dropna(subset=['v']).plot(column='v', cmap='YlGnBu', vmin=0, vmax=1.2,
           ax=axes[1], legend=True,
           legend_kwds={'shrink': 0.55, 'orientation': 'horizontal', 'pad': 0.01,
                        'label': 'additional relief (1,000 Kh per dwelling)'},
           linewidth=0.15, edgecolor='#ffffff')
    axes[1].set_title('additional relief of the targeted programme',
                      fontsize=14.5, loc='left')
    axes[1].text(0.01, 0.04, 'grey: tracts outside the programme',
                 transform=axes[1].transAxes, fontsize=11.5, color='#555555')

    for ax, tag in zip(axes, ['a', 'b']):
        ax.set_axis_off()
        ax.text(-0.02, 1.06, tag, transform=ax.transAxes, fontsize=19,
                fontweight='bold', va='bottom')

    out = ROOT / 'figures' / 'fig_policy_deltas.png'
    fig.tight_layout()
    fig.savefig(out, dpi=220, bbox_inches='tight')
    print('saved:', out)


if __name__ == '__main__':
    main()
