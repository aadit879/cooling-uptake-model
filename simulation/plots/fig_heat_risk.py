"""Vulnerability x adoption analysis (figs 21a-c + metric CSV).

Joins the Friesenecker heat-risk mapping (Final_Results, per-tract heat risk
index HRI and 5-class reclassification) to the simulation results on ZGEB_ID.

Outputs, written to <batch>/plots/ and <batch>/:
  fig21a_equity_typology_map.png   2x2 typology: 2019 risk class x 2050 adoption
  fig21b_divergence_map.png        delta risk (2019->2050) vs delta adoption (2025->2050)
  fig21c_vulnerability_metric.png  vulnerability-weighted comfort poverty over time
  vulnerability_metric.csv         the metric per year and scenario

Metric (idea 3): VWD(t) = sum_z [ w_z * UnmetKh_z(t) ] / sum_z NonCooledDw_z(t)
  with w_z = tract risk score HRI_Ave_z / citywide mean HRI. A plain
  risk-weighted residual discomfort per non-cooled dwelling: rises when
  discomfort concentrates in vulnerable tracts. Reported next to the
  unweighted value; the RATIO of the two is the concentration signal
  (>1 = discomfort sits disproportionately in vulnerable areas).

Usage:  python plots/21_plot_vulnerability.py [batch_dir]
        default batch = newest output/run_in/<date> with scenario subfolders.
"""

import sys
import os
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np
import pandas as pd
import geopandas as gpd

SIM_DIR = Path(__file__).parent.parent
ROOT = Path(__file__).resolve().parents[2]
# Directory holding the heat risk geopackages, see docs/INPUT_SCHEMA.md
RISK_DIR = Path(os.environ.get(
    'HEAT_RISK_DIR',
    SIM_DIR.parent / 'Data' / 'Socio_economic data'))

INK, MUTED, SURFACE = '#1a1a1a', '#6b7280', '#fbfaf7'
plt.rcParams.update({'figure.facecolor': SURFACE, 'savefig.facecolor': SURFACE,
                     'font.family': 'sans-serif', 'text.color': INK})

SCEN = 'ICHEC_RCP45'            # baseline scenario for the maps
SCEN_ALL = ['ICHEC_RCP45', 'MOHC_RCP85']


def latest_batch():
    cands = [p for p in (SIM_DIR / 'output' / 'run_in').iterdir()
             if (p / SCEN / 'tract_results.csv').exists()]
    return max(cands, key=lambda p: (p / SCEN / 'tract_results.csv').stat().st_mtime)


def load_risk(name):
    g = gpd.read_file(RISK_DIR / name)
    g['ZGEB_ID'] = g['ZGEB_ID'].astype(int)
    return g


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()
    out = batch / 'plots'
    out.mkdir(exist_ok=True)
    print(f'batch: {batch.name}')

    risk19 = load_risk('Heat_Risk_2019_Vienna_4mapping.gpkg')
    risk50 = load_risk('Heat_Risk_2050_RCP45_SSP2_Vienna_4mapping.gpkg')

    sim = pd.read_csv(batch / SCEN / 'tract_results.csv')

    # ----------------------------------------------------------- fig 21a
    s50 = sim[sim.year == 2050]
    m = risk19.merge(s50, left_on='ZGEB_ID', right_on='zsp_id', how='left')
    med_adopt = (m.dwellings_adopted.sum() / m.dwellings_total.sum())
    m['high_risk'] = m.HRI_Ave_RC >= 4
    m['low_adopt'] = m.adoption_rate < med_adopt

    # 4 types; order chosen so the problem class is first in the legend
    def typology(r):
        if pd.isna(r.adoption_rate) or pd.isna(r.HRI_Ave_RC):
            return np.nan
        if r.high_risk and r.low_adopt:
            return 0            # left behind
        if r.high_risk:
            return 1            # adapting under risk
        if r.low_adopt:
            return 2            # low risk, low adoption
        return 3                # low risk, adopting
    m['typ'] = m.apply(typology, axis=1)

    colors = ['#b2182b', '#ef8a62', '#9db8d2', '#dbe6ef']
    labels = [
        'high risk, low adoption  ("left behind")',
        'high risk, adopting',
        'lower risk, low adoption',
        'lower risk, adopting',
    ]
    fig, ax = plt.subplots(figsize=(10, 9))
    m.plot(column='typ', cmap=ListedColormap(colors), ax=ax,
           missing_kwds={'color': '#eeeeec', 'label': 'no data'},
           linewidth=0.15, edgecolor='white')
    ax.set_axis_off()
    ax.set_title('Heat risk (2019 classes 4-5) vs cooling adoption 2050\n'
                 f'{SCEN}, adoption below/above the citywide rate '
                 f'({100*med_adopt:.1f}%)', fontsize=12, loc='left')
    n_lb = int((m.typ == 0).sum())
    dw_lb = m.loc[m.typ == 0, 'dwellings_total'].sum()
    ax.legend(handles=[Patch(facecolor=c, label=l)
                       for c, l in zip(colors, labels)],
              loc='lower right', fontsize=9, frameon=False)
    ax.text(0.01, 0.01, f'"left behind": {n_lb} tracts, '
            f'{dw_lb/1000:.0f}k dwellings', transform=ax.transAxes,
            fontsize=10, fontweight='bold', color=colors[0])
    fig.savefig(out / 'fig21a_equity_typology_map.png', dpi=200,
                bbox_inches='tight')
    plt.close(fig)
    print(f'fig21a saved | left behind: {n_lb} tracts, {dw_lb/1000:.0f}k dwellings')

    # ----------------------------------------------------------- fig 21b
    s25 = sim[sim.year == 2025][['zsp_id', 'adoption_rate']].rename(
        columns={'adoption_rate': 'ad25'})
    d = risk19[['ZGEB_ID', 'HRI_Ave', 'geometry']].rename(
        columns={'HRI_Ave': 'hri19'})
    d = d.merge(risk50[['ZGEB_ID', 'HRI_Ave']].rename(
        columns={'HRI_Ave': 'hri50'}), on='ZGEB_ID')
    d = d.merge(s50[['zsp_id', 'adoption_rate']], left_on='ZGEB_ID',
                right_on='zsp_id').merge(s25, on='zsp_id')
    d['d_risk'] = d.hri50 - d.hri19
    d['d_adopt'] = d.adoption_rate - d.ad25
    # compounding = risk rises more than median while adoption grows less
    rk, ad = d.d_risk.median(), d.d_adopt.median()
    d['compound'] = np.select(
        [(d.d_risk > rk) & (d.d_adopt < ad), (d.d_risk > rk),
         (d.d_adopt < ad)],
        [0, 1, 2], default=3)
    colors_b = ['#762a83', '#c2a5cf', '#a6dba0', '#e7f0e4']
    labels_b = ['risk rising faster, adoption lagging',
                'risk rising faster, adoption keeping pace',
                'risk stable, adoption lagging',
                'risk stable, adoption keeping pace']
    fig, ax = plt.subplots(figsize=(10, 9))
    gpd.GeoDataFrame(d).plot(column='compound',
                             cmap=ListedColormap(colors_b), ax=ax,
                             linewidth=0.15, edgecolor='white')
    ax.set_axis_off()
    ax.set_title('Where vulnerability compounds: change in heat risk '
                 '(2019 to 2050)\nagainst change in adoption (2025 to 2050), '
                 'relative to the citywide median', fontsize=12, loc='left')
    ax.legend(handles=[Patch(facecolor=c, label=l)
                       for c, l in zip(colors_b, labels_b)],
              loc='lower right', fontsize=9, frameon=False)
    fig.savefig(out / 'fig21b_divergence_map.png', dpi=200,
                bbox_inches='tight')
    plt.close(fig)
    n_comp = int((d.compound == 0).sum())
    print(f'fig21b saved | compounding tracts: {n_comp}')

    # ----------------------------------------------------------- metric + fig 21c
    w = risk19.set_index('ZGEB_ID').HRI_Ave
    w = w / w.mean()
    rows = []
    for scen in SCEN_ALL:
        z = pd.read_csv(batch / scen / 'tract_results.csv')
        z['noncooled'] = z.dwellings_total - z.dwellings_adopted
        z['w'] = z.zsp_id.map(w)
        z = z.dropna(subset=['w'])
        for y, dy in z.groupby('year'):
            unw = dy.unmet_kh.sum() / dy.noncooled.sum()
            wgt = (dy.w * dy.unmet_kh).sum() / dy.noncooled.sum()
            rows.append({'scenario': scen, 'year': y,
                         'residual_kh_per_noncooled': round(unw, 1),
                         'vuln_weighted_kh': round(wgt, 1),
                         'concentration_ratio': round(wgt / unw, 4)})
    met = pd.DataFrame(rows)
    met.to_csv(batch / 'vulnerability_metric.csv', index=False)

    fig, ax = plt.subplots(figsize=(8, 4.6))
    for scen, c in zip(SCEN_ALL, ['#1f6fd0', '#b2182b']):
        dd = met[met.scenario == scen]
        ax.plot(dd.year, dd.concentration_ratio, color=c, lw=2, label=scen)
    ax.axhline(1.0, color=MUTED, lw=1, ls='--')
    ax.set_ylabel('vulnerability concentration of residual discomfort\n'
                  '(risk-weighted / unweighted Kh per non-cooled dwelling)')
    ax.set_xlabel('')
    ax.legend(frameon=False, fontsize=9)
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_title('Does residual heat discomfort concentrate in vulnerable '
                 'tracts?', fontsize=12, loc='left')
    fig.savefig(out / 'fig21c_vulnerability_metric.png', dpi=200,
                bbox_inches='tight')
    plt.close(fig)
    r25 = met[(met.scenario == SCEN) & (met.year == 2025)].concentration_ratio.iloc[0]
    r50 = met[(met.scenario == SCEN) & (met.year == 2050)].concentration_ratio.iloc[0]
    print(f'fig21c + vulnerability_metric.csv saved | concentration ratio '
          f'{SCEN}: 2025 {r25:.3f} -> 2050 {r50:.3f}')


if __name__ == '__main__':
    main()
