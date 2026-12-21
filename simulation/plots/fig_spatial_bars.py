"""Paper figure, results 4.1.4: adoption by heat risk class, 2050.

Dwelling weighted adoption rate in 2050 per heat risk class of the
Friesenecker et al. index (class 5 = most vulnerable). Class means over
hundreds of tracts are robust to the single seed noise of tract values.

Usage:  python run.py figures
"""

import sys
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import geopandas as gpd

plt.rcParams.update({
    'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'text.color': '#111111', 'axes.labelcolor': '#111111',
    'xtick.color': '#333333', 'ytick.color': '#333333',
    'xtick.labelsize': 15, 'ytick.labelsize': 15,
    'axes.labelsize': 16,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.spines.left': False,
    'axes.edgecolor': '#555555', 'axes.linewidth': 1.0,
    'ytick.left': False,
})

BASE = Path(__file__).parent.parent.parent
ROOT = Path(__file__).resolve().parents[2]
# Tract heat risk classes, see docs/INPUT_SCHEMA.md.
# Override the location with the HEAT_RISK_FILE environment variable.
RISK = Path(os.environ.get(
    'HEAT_RISK_FILE',
    BASE / 'Data' / 'Socio_economic data' / 'heat_risk.gpkg'))
COLORS = ['#2c7bb6', '#abd9e9', '#ffffbf', '#fdae61', '#d7191c']


def main():
    risk = gpd.read_file(RISK)[['ZGEB_ID', 'HRI_Ave_RC']]
    risk['ZGEB_ID'] = risk.ZGEB_ID.astype(str)
    z = pd.read_csv(ROOT / 'results' / 'adoption_moderate'
                    / 'tract_results.csv',
                    dtype={'zsp_id': str})
    d = z[z.year == 2050].merge(risk, left_on='zsp_id', right_on='ZGEB_ID')
    g = d.groupby('HRI_Ave_RC').agg(dw=('dwellings_total', 'sum'),
                                    ad=('dwellings_adopted', 'sum'))
    g['rate'] = 100 * g.ad / g.dw

    fig, ax = plt.subplots(figsize=(8.6, 5))
    bars = ax.bar(range(5), g.rate.values, width=0.62, color=COLORS,
                  edgecolor='#555555', linewidth=0.6)
    for i, (r, dw) in enumerate(zip(g.rate.values, g.dw.values)):
        ax.text(i, r + 0.7, f'{r:.1f}', ha='center', fontsize=14,
                fontweight='bold')
        ax.text(i, 1.6, f'{dw/1000:.0f}k', ha='center', fontsize=12,
                color='#333333')
    ax.set_xticks(range(5))
    ax.set_xticklabels(['1\nlowest risk', '2', '3', '4', '5\nhighest risk'],
                       fontsize=14)
    ax.set_ylabel('dwellings with active cooling in 2050 (%)')
    ax.set_ylim(0, 40)
    ax.grid(axis='y', color='#e6e6e6', lw=0.9)
    ax.set_axisbelow(True)

    out = ROOT / 'figures' / 'fig_spatial.png'
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print('saved:', out)


if __name__ == '__main__':
    main()
