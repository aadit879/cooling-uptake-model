"""How much heat is removed, and by what: the headline comfort figure.

Three bars per climate scenario, in degree-hours above 26 C per household per year:

  1. no cooling at all        - what the building does on its own (5RC, no-AC runs)
  2. cost-optimal cooling     - what the adopted equipment removes
  3. + passive renovation     - what deep renovation removes on top

    python plots/plot_heat_reduction.py [batch_dir] [year]

Writes into <batch>/plots/:
  heat_reduction.png          the three-bar comparison, one group per climate
"""

import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, out_dir,
                        INK, SEC, MUT, SEGCOL, CLIMATE_LABEL)

C_NOCOOL, C_COOLED, C_PASSIVE = '#898781', '#2a78d6', '#eb6834'


def no_cooling_kh(climate, year, by_segment=False):
    """Degree-hours with no cooling at all, from the 5RC archetypes.

    Dwelling-weighted overall, or per income segment. Income groups live in different
    building types (low income concentrated in old multi-family stock), so their
    no-cooling exposure differs - reporting one citywide figure for all three would
    hide exactly the inequality this figure is about.

    Loaded in a subprocess because the archetype module reads CLIMATE_MODEL at import.
    """
    period = 'present' if year <= 2035 else ('2050' if year <= 2060 else '2080')
    var = 'ARCHETYPES_' + ('PRESENT' if period == 'present' else period)
    code = f"""
import os
os.environ['CLIMATE_MODEL'] = '{climate}'
os.environ['PASSIVE_SCENARIO'] = 'none'
import data.archetypes as A
from data import ARCHETYPE_SHARES as SH
d = A.{var}
segs = ['low', 'mid', 'high']
num = {{s: 0.0 for s in segs}}
den = {{s: 0.0 for s in segs}}
tn = td = 0.0
for k, v in d.items():
    if not v.get('is_residential'):
        continue
    dw = v['stock'] * v['dwellings_per_building']
    kh = v['overheating_kh_no_cooling']
    tn += dw * kh
    td += dw
    for s in segs:
        w = dw * SH[k][s]
        num[s] += w * kh
        den[s] += w
print(tn / td, num['low'] / den['low'], num['mid'] / den['mid'], num['high'] / den['high'])
"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, '-c', code], cwd=root, capture_output=True, text=True)
    vals = [float(x) for x in out.stdout.strip().splitlines()[-1].split()]
    return dict(zip(['low', 'mid', 'high'], vals[1:])) if by_segment else vals[0]


def summary(batch, run, year):
    p = os.path.join(batch, run, 'scenario_summary.csv')
    if not os.path.exists(p):
        return None
    d = pd.read_csv(p).set_index('year')
    return d.loc[year] if year in d.index else None


def heat_reduction(batch, out, climates, year):
    fig, ax = plt.subplots(figsize=(4.6 * len(climates) + 2.5, 5.8))
    clean(ax)
    x = np.arange(len(climates))
    w = 0.26
    for i, (lab, col, get) in enumerate([
            ('No cooling', C_NOCOOL, lambda c: no_cooling_kh(c, year)),
            ('Cost-optimal cooling', C_COOLED,
             lambda c: summary(batch, f'{c}_none', year).residual_kh_per_household),
            ('+ deep renovation', C_PASSIVE,
             lambda c: summary(batch, f'{c}_high_ren03', year).residual_kh_per_household)]):
        vals = [get(c) for c in climates]
        pos = x + (i - 1) * w
        ax.bar(pos, vals, w, color=col, label=lab)
        for p, v in zip(pos, vals):
            ax.text(p, v + max(vals) * 0.015, f'{v:,.0f}', ha='center', fontsize=10, color=INK)
        if i == 0:
            base = vals
        else:
            for p, v, b in zip(pos, vals, base):
                ax.text(p, v + max(base) * 0.06, f'−{100 * (1 - v / b):.0f}%',
                        ha='center', fontsize=9.5, color=col, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels([CLIMATE_LABEL[c] for c in climates], fontsize=11)
    ax.set_ylabel('Degree-hours above 26 °C\nper household per year')
    ax.legend(frameon=False, fontsize=10.5)
    ax.set_title(f'How much summer heat households still endure in {year}\n'
                 'cooling removes most of it; renovation removes more of what remains',
                 fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'heat_reduction.png'), dpi=200)
    plt.close(fig)
    print('  heat_reduction.png')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    year = int(sys.argv[2]) if len(sys.argv) > 2 else 2050
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    out = out_dir(batch)
    climates = available_climates(batch)
    print(f'writing to {out}/')
    heat_reduction(batch, out, climates, year)


if __name__ == '__main__':
    main()
