"""WTP (penalty-level) sensitivity figure: uncertain adoption level, robust passive benefit.

Reads the table written by sensitivity_penalty.py
(output/sensitivity_penalty_<climate>.csv). Run that first if it is missing.

    python plots/plot_penalty_sensitivity.py [climate]     # default ICHEC_RCP45

Writes: output/sensitivity_penalty_<climate>.png
"""

import os
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (apply_style, clean, INK, SEC, C_NONE, C_ELE, C_HIGH,
                        OBS_YEARS, OBS_VALS, CLIMATE_LABEL)

YEARS = [2025, 2030, 2040, 2050, 2080]


def main():
    climate = sys.argv[1] if len(sys.argv) > 1 else 'ICHEC_RCP45'
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    csv = os.path.join('output', f'sensitivity_penalty_{climate}.csv')
    if not os.path.exists(csv):
        raise SystemExit(f'{csv} not found - run sensitivity_penalty.py first')
    d = pd.read_csv(csv).sort_values('penalty_scale').reset_index(drop=True)

    apply_style()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 5), width_ratios=[1.2, 1])
    clean(a1, axis='both')
    clean(a2)

    # Left: adoption band across the WTP range
    lo = [d.iloc[0][f'none_adopt_{y}'] for y in YEARS]
    ce = [d.iloc[1][f'none_adopt_{y}'] for y in YEARS]
    hi = [d.iloc[-1][f'none_adopt_{y}'] for y in YEARS]
    a1.fill_between(YEARS, lo, hi, color=C_NONE, alpha=0.18,
                    label=f'WTP range (scale {d.penalty_scale.min()}-{d.penalty_scale.max()})')
    a1.plot(YEARS, ce, 'o-', color=C_NONE, lw=2.6, ms=7, label='central WTP (scale 0.1)')
    a1.plot(OBS_YEARS, OBS_VALS, 'o', color=INK, ms=7, label='observed (Mikrozensus)')
    a1.annotate(f'{lo[3]:.0f}-{hi[3]:.0f}% in 2050', (2050, (lo[3] + hi[3]) / 2),
                textcoords='offset points', xytext=(-95, 10), fontsize=10.5, color=SEC)
    a1.set_xlabel('Year')
    a1.set_ylabel('Residential buildings with cooling (%)')
    a1.set_ylim(0, 105)
    a1.legend(frameon=False, fontsize=9.5, loc='upper left')
    a1.set_title('Adoption level depends on the assumed\ncomfort valuation ...',
                 fontsize=12.5, color=INK, loc='left')

    # Right: passive benefit at each WTP level
    x = np.arange(len(d))
    w = 0.38
    a2.bar(x - w / 2, -d['passive_elec_pct'], w, color=C_ELE, label='Electricity saved by passive')
    a2.bar(x + w / 2, -d['passive_cost_pct'], w, color=INK, label='Total cost saved by passive')
    for xi in range(len(d)):
        a2.text(xi - w / 2, -d['passive_elec_pct'][xi] + 0.5, f'{-d["passive_elec_pct"][xi]:.0f}%',
                ha='center', fontsize=10.5, color=INK)
        a2.text(xi + w / 2, -d['passive_cost_pct'][xi] + 0.5, f'{-d["passive_cost_pct"][xi]:.0f}%',
                ha='center', fontsize=10.5, color=INK)
    tags = ['(low)', '(central)', '(high)']
    a2.set_xticks(x)
    a2.set_xticklabels([f'{s}\n{tags[i] if i < 3 else ""}'
                        for i, s in enumerate(d['penalty_scale'])], fontsize=10.5)
    a2.set_xlabel('Comfort valuation (PENALTY_SCALE)')
    a2.set_ylabel('Saving from deep passive renovation (%)')
    a2.set_ylim(0, max(-d['passive_elec_pct']) * 1.25)
    a2.legend(frameon=False, fontsize=9.5)
    a2.set_title('... but the passive benefit\nis robust to it', fontsize=12.5, color=INK, loc='left')

    fig.suptitle(f'Sensitivity to the discomfort price - {CLIMATE_LABEL.get(climate, climate)}',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out = os.path.join('output', f'sensitivity_penalty_{climate}.png')
    fig.savefig(out, dpi=200)
    print(f'saved {out}')


if __name__ == '__main__':
    main()
