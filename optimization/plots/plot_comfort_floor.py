"""Comfort-floor (equity target) scenarios: adoption paths and what limits them.

    python plots/plot_comfort_floor.py [batch_dir] [baseline_dir]

Writes into <batch>/plots/:
  comfort_floor_levels.png   adoption under the three target levels (1000/300/50 Kh)
                             vs the unconstrained baseline
  comfort_floor_ramp.png     floor 300 under different market delivery capacities
                             (organic / x1.5 / x2 / earlier maturity / unlimited bound)
"""

import os
import sys

import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (apply_style, clean, residential_adoption, out_dir, INK, SEC,
                        OBS_YEARS, OBS_VALS)

BATCH_DEFAULT = 'output/comfort_floor'
BASE_DEFAULT = 'output/2026-09-12_production/ICHEC_RCP45_none'

LEVELS = [
    ('ICHEC_RCP45_none_floor1000', 'Comfort floor 1,000 Kh (no severe heat)', '#86b6ef', '-'),
    ('ICHEC_RCP45_none_floor300', 'Comfort floor 300 Kh (mild discomfort only)', '#2a78d6', '-'),
    ('ICHEC_RCP45_none_floor50', 'Comfort floor 50 Kh (near-full comfort)', '#1f3e73', '-'),
]
RAMPS = [
    ('ICHEC_RCP45_none_floor300', 'Organic market (fitted S-curve)', '#2a78d6', '-'),
    ('ICHEC_RCP45_none_floor300_mid2028', 'Market matures 5 yr earlier', '#1baf7a', '-'),
    ('ICHEC_RCP45_none_floor300_ramp1.5', 'Delivery capacity x1.5', '#eda100', '-'),
    ('ICHEC_RCP45_none_floor300_ramp2.0', 'Delivery capacity x2', '#eb6834', '-'),
    ('ICHEC_RCP45_none_floor300_capfree', 'Unlimited delivery (analytic bound)', '#898781', (0, (4, 2))),
]


def panel(ax, batch, base, series, title):
    clean(ax, axis='both')
    y, v = residential_adoption(base)
    ax.plot(y, v, color=INK, lw=2.4, ls=(0, (1, 1.2)), label='No target (cost-optimal)')
    for folder, lab, col, ls in series:
        path = os.path.join(batch, folder)
        if not os.path.exists(os.path.join(path, 'adoption_summary.csv')):
            print(f'  missing: {folder}')
            continue
        y, v = residential_adoption(path)
        ax.plot(y, v, color=col, ls=ls, lw=2.2, label=lab)
    ax.plot(OBS_YEARS, OBS_VALS, 'o', color=INK, ms=6, label='Observed (Mikrozensus)')
    ax.axvline(2040, color=SEC, lw=1, ls=':', alpha=0.7)
    ax.text(2040.6, 4, 'target year', fontsize=9, color=SEC)
    ax.set_xlabel('Year')
    ax.set_ylabel('Residential buildings with cooling (%)')
    ax.set_ylim(0, 105)
    ax.legend(frameon=False, fontsize=9, loc='lower right')
    ax.set_title(title, fontsize=12.5, color=INK, loc='left')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else BATCH_DEFAULT
    base = sys.argv[2] if len(sys.argv) > 2 else BASE_DEFAULT
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    out = out_dir(batch)
    print(f'writing to {out}/')

    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    panel(ax, batch, base, LEVELS,
          'Equity target: how strict a comfort floor changes adoption\n'
          '(ICHEC RCP4.5, no passive measures - all three levels coincide: the market cap binds)')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'comfort_floor_levels.png'), dpi=200)
    plt.close(fig)
    print('  comfort_floor_levels.png')

    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    panel(ax, batch, base, RAMPS,
          'What actually delivers the target: market capacity, not the target level\n'
          '(comfort floor 300 Kh from 2040, ICHEC RCP4.5)')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'comfort_floor_ramp.png'), dpi=200)
    plt.close(fig)
    print('  comfort_floor_ramp.png')


if __name__ == '__main__':
    main()
