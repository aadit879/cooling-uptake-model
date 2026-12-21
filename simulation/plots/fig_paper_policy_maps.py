"""Paper figure 4.1.5: endured heat 2050 across policy cases, five maps."""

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
RISK = (SIM.parent / 'Data' / 'Socio_economic data'
        / 'f94ed675e15cd06a93a069b465529b40' / 'Final_Results'
        / 'Heat_Risk_2019_Vienna_4mapping.gpkg')


def tract_kh(folders):
    frames = []
    for f in folders:
        z = pd.read_csv(f / 'sim_zsp_results.csv')
        frames.append(z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total']])
    g = pd.concat(frames).groupby('zsp_id').mean()
    return (g.unmet_kh / g.dwellings_total) / 1000


def main():
    geo = gpd.read_file(RISK)[['ZGEB_ID', 'geometry']]

    frames = []
    for i in range(1, 16):
        z = pd.read_csv(SIM / f'output/ensemble/seed_{i}/sim_zsp_results.csv')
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
        'baseline': tract_kh([SIM / f'output/ensemble/seed_{i}' for i in range(1, 16)]),
        'targeted programme': tract_kh(sorted((SIM / 'output/policies/P5_targeted').glob('seed_*'))),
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

    out = SIM / 'output' / 'policies' / 'fig_paper_policy_maps.png'
    fig.savefig(out, dpi=170, bbox_inches='tight')
    print('saved:', out)


if __name__ == '__main__':
    main()
