"""Paper figure 4.1.5: endured heat 2050 across policy cases, five maps."""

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


def tract_kh(folders):
    frames = []
    for f in folders:
        z = pd.read_csv(f / 'tract_results.csv', dtype={'zsp_id': str})
        frames.append(z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total']])
    g = pd.concat(frames).groupby('zsp_id').mean()
    return (g.unmet_kh / g.dwellings_total) / 1000


def _seed_numbers():
    """Seed numbers present in the reference run."""
    base = ROOT / 'results' / 'adoption_moderate'
    return sorted(int(p.name.split('_')[1])
                  for p in base.glob('seed_*'))


def main():
    geo = gpd.read_file(RISK)[['ZGEB_ID', 'geometry']]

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

    maps = {
        'no adoption': (g.unmet_kh / (U + 0.5 * P).clip(lower=1e-9)) / 1000,
        'baseline': tract_kh([ROOT / f'results/adoption_moderate/seed_{i}' for i in _seed_numbers()]),
        'targeted programme': tract_kh(sorted((ROOT / 'results/policies/targeted_programme').glob('seed_*'))),
    }

    fig, axes = plt.subplots(1, 3, figsize=(24, 8))
    for ax, (name, s) in zip(axes.flat, maps.items()):
        m = geo.copy()
        m['kh'] = m.ZGEB_ID.map(s)
        m.plot(column='kh', cmap='YlOrRd', vmin=2.5, vmax=11, ax=ax,
               missing_kwds={'color': '#eeeeec'}, linewidth=0.08,
               edgecolor='white')
        ax.set_title(name, fontsize=17, loc='left')
        ax.set_axis_off()
    sm = plt.cm.ScalarMappable(cmap='YlOrRd',
                               norm=plt.Normalize(vmin=2.5, vmax=11))
    cb = fig.colorbar(sm, ax=axes, fraction=0.03, shrink=0.6,
                      orientation='horizontal', pad=0.03)
    cb.set_label('endured heat 2050 (1,000 Kh per dwelling)', fontsize=15)
    cb.ax.tick_params(labelsize=14)

    out = ROOT / 'figures' / 'fig_policy_maps.png'
    fig.savefig(out, dpi=170, bbox_inches='tight')
    print('saved:', out)


if __name__ == '__main__':
    main()
