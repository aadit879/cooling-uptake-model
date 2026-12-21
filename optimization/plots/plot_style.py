"""Shared style + data helpers for the optimization result plots."""

import os
import pandas as pd
import matplotlib.pyplot as plt

INK, SEC, MUT, GRID, SURF = '#0b0b0b', '#52514e', '#898781', '#e1e0d9', '#fcfcfb'
C_NONE, C_LOW, C_HIGH = '#2a78d6', '#1baf7a', '#eb6834'
C_INV, C_MNT, C_ELE, C_PEN = '#2a78d6', '#86b6ef', '#eb6834', '#eda100'
SEGCOL = {'high': '#4a3aa7', 'mid': '#eda100', 'low': '#e34948'}

# Observed Vienna AC ownership (Stadt Wien Energiebericht 2012; Statistik Austria
# Mikrozensus 2020/2022/2024) - household shares
OBS_YEARS = [2012, 2020, 2022, 2024]
OBS_VALS = [1.8, 5.3, 7.8, 10.0]

SCENARIO_LABEL = {
    'none': 'No passive measures',
    'low': 'Passive low (1.5%/yr renovation)',
    'high': 'Passive high (1.5%/yr renovation)',
    'low_ren03': 'Passive low (3%/yr, Renovation Wave)',
    'high_ren03': 'Passive high (3%/yr, Renovation Wave)',
}
SCENARIO_STYLE = {
    'none': (C_NONE, '-'),
    'low': (C_LOW, '-'),
    'high': (C_HIGH, '-'),
    'low_ren03': (C_LOW, (0, (5, 2))),
    'high_ren03': (C_HIGH, (0, (5, 2))),
}
CLIMATE_LABEL = {'ICHEC_RCP45': 'ICHEC RCP4.5 (moderate)',
                 'ICHEC_RCP85': 'ICHEC RCP8.5 (strong)',
                 'MOHC_RCP85': 'MOHC RCP8.5 (extreme)'}


def apply_style():
    plt.rcParams.update({'font.family': 'Segoe UI', 'text.color': INK,
                         'axes.edgecolor': '#c3c2b7', 'axes.labelcolor': SEC,
                         'xtick.color': MUT, 'ytick.color': MUT,
                         'axes.facecolor': SURF, 'figure.facecolor': SURF,
                         'font.size': 11})


def clean(ax, axis='y'):
    ax.grid(True, axis=axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)


def residential_adoption(run_dir):
    """(years, %) of residential buildings with cooling, stock-weighted."""
    s = pd.read_csv(os.path.join(run_dir, 'adoption_summary.csv'))
    res = s[s['building_category'].str.strip().str.startswith(('SFH', 'MFH'))]
    w = res['total_stock']
    years = sorted(int(c) for c in s.columns if c.isdigit())
    return years, [float((res[str(y)] * w).sum() / w.sum()) for y in years]


def cost_totals(run_dir):
    """Discounted totals row (billion EUR fields available as *_eur)."""
    t = pd.read_csv(os.path.join(run_dir, 'cost_breakdown.csv'))
    return t[t['year'] == 'TOTAL'].iloc[0]


def cost_by_year(run_dir):
    t = pd.read_csv(os.path.join(run_dir, 'cost_breakdown.csv'))
    return t[t['year'] != 'TOTAL'].assign(year=lambda d: d['year'].astype(int))


def out_dir(batch_dir):
    d = os.path.join(batch_dir, 'plots')
    os.makedirs(d, exist_ok=True)
    return d


def newest_batch():
    """Newest *_production folder under output/ - the default batch for all plot scripts."""
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output')
    cands = sorted(d for d in os.listdir(root)
                   if d.endswith('_production') and os.path.isdir(os.path.join(root, d)))
    if not cands:
        raise SystemExit('no *_production batch found under output/')
    return os.path.join('output', cands[-1])


ALL_CLIMATES = ['ICHEC_RCP45', 'ICHEC_RCP85', 'MOHC_RCP85']


def available_climates(batch_dir, scenario='none'):
    """Climates actually present in a batch (the run matrix varies between batches)."""
    found = [c for c in ALL_CLIMATES
             if os.path.exists(os.path.join(batch_dir, f'{c}_{scenario}', 'adoption_summary.csv'))]
    return found or ALL_CLIMATES
