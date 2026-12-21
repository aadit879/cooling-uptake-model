"""Adoption by income segment per residential archetype (the equity figure).

    python plots/plot_adoption_by_segment.py [batch_dir] [climate]

Writes into <batch>/plots/:
  adoption_by_segment_<climate>.png   4x4 grid (building type x construction
      period), three income segments, no-passive (solid) vs passive-high at
      Renovation-Wave pace (dashed)
"""

import os
import sys

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, apply_style, clean, out_dir, INK, SEGCOL,
                        CLIMATE_LABEL)

SCENS = [('none', '-', 'no passive'), ('high_ren03', (0, (4, 2)), 'passive high 3%/yr')]
CAT_LABEL = {'SFHdh': 'SFH detached', 'SFHsdh': 'SFH semi-det.',
             'MFH_1_Mehrfamilienwohngebaeude_klein': 'MFH small',
             'MFH_2_Mehrfamilienwohngebaeude_grosz': 'MFH large'}
PERIODS = [1890, 1945, 1981, 2001]
PERIOD_LABEL = {1890: '1890-1944', 1945: '1945-1980', 1981: '1981-2000', 2001: '2001-2011'}


def segment_stock():
    """Households denominator per (category, period, segment) from the registry."""
    os.environ.setdefault('PASSIVE_SCENARIO', 'none')
    from data.archetypes import ARCHETYPES, ARCHETYPE_SHARES
    stock = {}
    for a, r in ARCHETYPES.items():
        if r.get('is_residential'):
            key = (r['building_category'].strip(), r['construction_period_start'])
            for s, sh in ARCHETYPE_SHARES[a].items():
                stock[(key, s)] = stock.get((key, s), 0) + r['stock'] * sh
    return stock


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else None
    climate = sys.argv[2] if len(sys.argv) > 2 else 'ICHEC_RCP45'
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    sys.path.insert(0, here)
    if batch is None:
        batch = newest_batch()
    apply_style()
    out = out_dir(batch)
    stock = segment_stock()

    data = {}
    for scen, _, _ in SCENS:
        df = pd.read_csv(os.path.join(batch, f'{climate}_{scen}', 'adoption_results.csv'))
        df['cat'] = df['building_category'].str.strip()
        data[scen] = df.groupby(['cat', 'construction_period_start', 'segment', 'year'])['buildings'] \
                       .sum().reset_index()

    fig, axes = plt.subplots(4, 4, figsize=(14, 11.5), sharex=True, sharey=True)
    for i, cat in enumerate(CAT_LABEL):
        for j, per in enumerate(PERIODS):
            ax = axes[i][j]
            clean(ax, axis='both')
            for seg in ['high', 'mid', 'low']:
                st = stock.get(((cat, per), seg), 0)
                if st <= 0:
                    continue
                for scen, ls, slab in SCENS:
                    g = data[scen]
                    sel = g[(g['cat'] == cat) & (g['construction_period_start'] == per)
                            & (g['segment'] == seg)]
                    if len(sel) == 0:
                        continue
                    ax.plot(sel['year'], 100 * sel['buildings'] / st, color=SEGCOL[seg],
                            ls=ls, lw=1.8,
                            label=f'{seg} income, {slab}' if (i == 0 and j == 0) else None)
            if i == 0:
                ax.set_title(PERIOD_LABEL[per], fontsize=10, color=INK)
            if j == 0:
                ax.set_ylabel(f'{CAT_LABEL[cat]}\nadoption (%)', fontsize=9.5)
            ax.set_ylim(0, 105)
    axes[0][0].legend(frameon=False, fontsize=7.5, loc='upper left')
    fig.suptitle(f'Adoption by income segment per archetype - {CLIMATE_LABEL.get(climate, climate)}\n'
                 'solid = no passive, dashed = passive high at Renovation-Wave pace (3%/yr)',
                 fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    name = f'adoption_by_segment_{climate}.png'
    fig.savefig(os.path.join(out, name), dpi=150)
    plt.close(fig)
    print(f'  {name}')


if __name__ == '__main__':
    main()
