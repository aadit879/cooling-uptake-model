"""Paper figure, results 4.1.4: spatial pattern, two map panels.

Panel a: equity typology 2050 (heat risk classes 4 and 5 vs adoption below
or above the citywide rate), ensemble mean of 15 seeds.
Panel b: portable share of installed units per tract, ensemble mean.

Usage:  python plots/fig_paper_spatial_maps.py
Writes: results/adoption_moderate/fig_paper_spatial_maps.png
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

plt.rcParams.update({
    'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'text.color': '#111111',
})

SIM = Path(__file__).parent.parent
ROOT = Path(__file__).resolve().parents[2]
BASE = SIM.parent
# Tract heat risk classes, see docs/INPUT_SCHEMA.md.
# Override the location with the HEAT_RISK_FILE environment variable.
RISK = Path(os.environ.get(
    'HEAT_RISK_FILE',
    BASE / 'Data' / 'Socio_economic data' / 'heat_risk.gpkg'))
ENS = ROOT / 'results' / 'adoption_moderate'


def main():
    geo = gpd.read_file(RISK)[['ZGEB_ID', 'HRI_Ave_RC', 'geometry']]
    geo['ZGEB_ID'] = geo.ZGEB_ID.astype(str)
    ens = pd.read_csv(ENS / 'ensemble_tract_2050.csv',
                      dtype={'zsp_id': str})

    frames = []
    for sd in sorted(ENS.glob('seed_*')):
        z = pd.read_csv(sd / 'tract_results.csv', dtype={'zsp_id': str})
        frames.append(z[z.year == 2050][['zsp_id', 'dwellings_adopted',
                                         'dwellings_total']])
    a = pd.concat(frames).groupby('zsp_id').mean()
    city = a.dwellings_adopted.sum() / a.dwellings_total.sum()

    m = geo.merge(ens, left_on='ZGEB_ID', right_on='zsp_id', how='left')
    m['high_risk'] = m.HRI_Ave_RC >= 4
    m['low_adopt'] = m.adoption_mean / 100 < city

    def typ(r):
        if pd.isna(r.adoption_mean) or pd.isna(r.HRI_Ave_RC):
            return np.nan
        if r.high_risk and r.low_adopt:
            return 0
        if r.high_risk:
            return 1
        if r.low_adopt:
            return 2
        return 3
    m['typ'] = m.apply(typ, axis=1)

    fig, axes = plt.subplots(1, 2, figsize=(16, 7.2))

    colors = ['#b2182b', '#ef8a62', '#9db8d2', '#dbe6ef']
    labels = ['high risk, below citywide adoption',
              'high risk, above citywide adoption',
              'lower risk, below citywide adoption',
              'lower risk, above citywide adoption']
    m.plot(column='typ', cmap=ListedColormap(colors), ax=axes[0],
           missing_kwds={'color': '#eeeeec'}, linewidth=0.12,
           edgecolor='white')
    axes[0].legend(handles=[Patch(facecolor=c, label=l)
                            for c, l in zip(colors, labels)],
                   loc='lower right', fontsize=10.5, frameon=False)

    m.plot(column='portable_share', cmap='YlOrRd', ax=axes[1],
           vmin=0.3, vmax=0.85, legend=True,
           legend_kwds={'shrink': 0.65,
                        'label': 'portable share of installed units'},
           missing_kwds={'color': '#eeeeec'}, linewidth=0.12,
           edgecolor='white')
    belt = m[m.HRI_Ave_RC >= 4]
    belt.dissolve().boundary.plot(ax=axes[1], color='#1a1a1a', linewidth=1.2)
    axes[1].text(0.62, 0.97, 'outline: heat risk classes 4 and 5',
                 transform=axes[1].transAxes, fontsize=11.5, color='#1a1a1a')

    for ax, tag in zip(axes, ['a', 'b']):
        ax.set_axis_off()
        ax.text(0.01, 0.98, tag, transform=ax.transAxes, fontsize=19,
                fontweight='bold', va='top')

    out = ROOT / 'figures' / 'fig_spatial_maps.png'
    fig.tight_layout()
    fig.savefig(out, dpi=250, bbox_inches='tight')
    print('saved:', out)


if __name__ == '__main__':
    main()
