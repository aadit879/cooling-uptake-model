"""Paper figure, results 4.1.5: policy response, two panels.

Panel a: policy plane, change in adoption (x) vs change in endured heat (y)
per scenario against the baseline, 2050.
Panel b: map of the change in endured heat per dwelling under the targeted
programme, showing the relief landing in the vulnerable belt.

Usage:  python plots/fig_paper_policy.py
"""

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
    'xtick.labelsize': 13, 'ytick.labelsize': 13,
    'axes.labelsize': 14,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.edgecolor': '#555555', 'axes.linewidth': 1.0,
})

SIM = Path(__file__).parent.parent
RISK = (SIM.parent / 'Data' / 'Socio_economic data'
        / 'f94ed675e15cd06a93a069b465529b40' / 'Final_Results'
        / 'Heat_Risk_2019_Vienna_4mapping.gpkg')

LABELS = {'P1_consent': 'consent reform', 'P2_subsidy': 'subsidy',
          'P3_market': 'market scenario', 'P4_shading': 'shading',
          'P5_targeted': 'targeted', 'P6_combined': 'combined'}
COLORS = {'P1_consent': '#0072B2', 'P2_subsidy': '#56B4E9',
          'P3_market': '#999999', 'P4_shading': '#009E73',
          'P5_targeted': '#D55E00', 'P6_combined': '#1a1a1a'}


def main():
    df = pd.read_csv(SIM / 'output' / 'policies' / 'policy_comparison_2050.csv',
                     index_col=0)
    base = df.loc['base']

    fig, axes = plt.subplots(1, 2, figsize=(15, 6.2),
                             gridspec_kw={'width_ratios': [1, 1.15]})

    # ---- panel a: policy plane
    ax = axes[0]
    ax.axhline(0, color='#cccccc', lw=1)
    ax.axvline(0, color='#cccccc', lw=1)
    for pol, lab in LABELS.items():
        dx = df.loc[pol, 'adopt'] - base.adopt
        dy = (df.loc[pol, 'kh'] - base.kh) / 1000
        ax.scatter(dx, dy, s=130, color=COLORS[pol], zorder=3)
        off = {'P1_consent': (0.25, 0.02), 'P2_subsidy': (0.25, 0.02),
               'P3_market': (-0.3, 0.05), 'P4_shading': (0.25, 0.0),
               'P5_targeted': (-0.25, 0.0), 'P6_combined': (0.25, 0.0)}[pol]
        ha = 'right' if pol in ('P3_market', 'P5_targeted') else 'left'
        ax.text(dx + off[0], dy + off[1], lab, fontsize=12.5, ha=ha,
                va='center', color=COLORS[pol])
    ax.set_xlabel('change in adoption 2050 (percentage points)')
    ax.set_ylabel('change in endured heat 2050 (1,000 Kh per dwelling)')
    ax.grid(color='#eeeeee', lw=0.8)
    ax.set_axisbelow(True)

    # ---- panel b: targeted programme Kh change map
    geo = gpd.read_file(RISK)[['ZGEB_ID', 'geometry']]

    def tract_kh(folders):
        frames = []
        for f in folders:
            z = pd.read_csv(f / 'sim_zsp_results.csv')
            z = z[z.year == 2050][['zsp_id', 'unmet_kh', 'dwellings_total']]
            frames.append(z)
        g = pd.concat(frames).groupby('zsp_id').mean()
        return g.unmet_kh / g.dwellings_total

    kb = tract_kh([SIM / 'output' / 'ensemble' / f'seed_{i}' for i in range(1, 6)])
    kp = tract_kh(sorted((SIM / 'output' / 'policies' / 'P5_targeted').glob('seed_*')))
    d = ((kp - kb) / 1000).rename('dkh')

    risk = gpd.read_file(RISK)[['ZGEB_ID', 'HRI_Ave_RC']]
    belt_ids = set(risk.loc[risk.HRI_Ave_RC >= 4, 'ZGEB_ID'])

    m = geo.merge(d, left_on='ZGEB_ID', right_index=True, how='left')
    m['relief'] = -m.dkh
    m.loc[~m.ZGEB_ID.isin(belt_ids), 'relief'] = float('nan')
    ax = axes[1]
    m.plot(color='#f0efed', ax=ax, linewidth=0.2, edgecolor='#ffffff')
    m.dropna(subset=['relief']).plot(column='relief', cmap='YlGnBu',
           vmin=0, vmax=1.2, ax=ax, legend=True,
           legend_kwds={'shrink': 0.55, 'orientation': 'horizontal',
                        'pad': 0.01, 'label':
                        'endured heat avoided (1,000 Kh per dwelling)'},
           linewidth=0.2, edgecolor='#ffffff')
    m.dissolve().boundary.plot(ax=ax, color='#bbbbbb', linewidth=0.8)
    ax.text(0.01, 0.04, 'grey: tracts outside the programme',
            transform=ax.transAxes, fontsize=12, color='#555555')
    ax.set_axis_off()

    for ax2, tag in zip(axes, ['a', 'b']):
        ax2.text(0.0, 1.03, tag, transform=ax2.transAxes, fontsize=19,
                 fontweight='bold', va='bottom')

    out = SIM / 'output' / 'policies' / 'fig_paper_policy.png'
    fig.tight_layout()
    fig.savefig(out, dpi=250, bbox_inches='tight')
    print('saved:', out)


if __name__ == '__main__':
    main()
