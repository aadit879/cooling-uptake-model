"""Residual discomfort per household over time - the optimization counterpart of the
simulation's fig14 (same metric, same unit: degree-hours above 26 C per household per
year, all dwellings in the denominator).

Includes the simulation's 2010-2024 hindcast as historical context, and the
"2010 comfort" reference line that motivates the comfort target.

    python plots/plot_unmet_discomfort.py [batch_dir]

Writes into <batch>/plots/:
  unmet_discomfort.png
"""

import os
import sys

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, out_dir,
                        INK, SEC, CLIMATE_LABEL)

BLUE, RED = '#2a78d6', '#c23b22'
SCENARIOS = [('none', '-', 2.6, 'no passive'),
             ('high', (0, (5, 2)), 2.0, 'passive high'),
             ('high_ren03', (0, (2, 1.5)), 2.0, 'passive high 3%/yr')]
COLORS = {'ICHEC_RCP45': BLUE, 'MOHC_RCP85': RED,
          'ICHEC_RCP85': '#7a5fb5'}
TARGET_KH = 1200          # ~2010 comfort level (simulation hindcast ~1,250)

SIM_HINDCAST = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), 'simulation', 'output', 'run_in', '2026-09-15',
    'ICHEC_RCP45', 'sim_yearly_results.csv')


def summary(batch, run):
    p = os.path.join(batch, run, 'scenario_summary.csv')
    return pd.read_csv(p) if os.path.exists(p) else None


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    out = out_dir(batch)
    climates = available_climates(batch)

    fig, ax = plt.subplots(figsize=(10, 6))
    clean(ax, axis='both')

    # simulation hindcast 2010-2024 for historical context
    if os.path.exists(SIM_HINDCAST):
        h = pd.read_csv(SIM_HINDCAST)
        h = h[h.year <= 2024]
        ax.plot(h.year, h.unmet_kh_total / h.dwellings_total, color=INK, lw=2.2,
                label='Historical (simulation hindcast)')

    for climate in climates:
        for scen, ls, lw, slab in SCENARIOS:
            d = summary(batch, f'{climate}_{scen}')
            if d is None:
                continue
            ax.plot(d.year, d.residual_kh_per_household, color=COLORS[climate],
                    ls=ls, lw=lw,
                    label=f'{CLIMATE_LABEL[climate].split(" (")[0]}, {slab}')

    ax.axhline(TARGET_KH, color=SEC, lw=1.6, ls=':')
    ax.text(2076, TARGET_KH * 1.06, f'2010 comfort level ({TARGET_KH} Kh)',
            fontsize=14, color=SEC, ha='right')

    ax.set_xlabel('Year', fontsize=18)
    ax.set_ylabel('Degree-hours above 26 °C\nper household per year', fontsize=18)
    ax.tick_params(labelsize=17)
    ax.set_xlim(2010, 2080)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=13, loc='upper right')
    ax.set_title('Residual discomfort per household', fontsize=20, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'unmet_discomfort.png'), dpi=200)
    plt.close(fig)
    print('  unmet_discomfort.png')


if __name__ == '__main__':
    main()
