"""Remaining discomfort in physical units (household degree-hours).

Uses the undiscounted unmet_kh_households column (reporting.py): degree-hours
above 26 C summed over every household that experiences them - non-adopters'
full overheating plus adopters' capacity shortfall.

    python plots/plot_discomfort.py [batch_dir]

Writes into <batch>/plots/:
  discomfort_trajectories.png   billion household-Kh per 5-year period,
                                3 climate panels x 5 scenarios
"""

import os
import sys

import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, apply_style, clean, cost_by_year, out_dir, INK,
                        SCENARIO_LABEL, SCENARIO_STYLE, CLIMATE_LABEL)

CLIMATES = ['ICHEC_RCP45', 'ICHEC_RCP85', 'MOHC_RCP85']
SCENARIOS = ['none', 'low', 'high', 'low_ren03', 'high_ren03']


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    out = out_dir(batch)
    print(f'writing to {out}/')

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 5), sharey=True)
    for ax, climate in zip(axes, CLIMATES):
        clean(ax, axis='both')
        for scen in SCENARIOS:
            path = os.path.join(batch, f'{climate}_{scen}')
            if not os.path.exists(os.path.join(path, 'cost_breakdown.csv')):
                continue
            d = cost_by_year(path)
            if 'unmet_kh_households' not in d.columns:
                raise SystemExit('batch has no unmet_kh_households column - re-run the model')
            col, ls = SCENARIO_STYLE[scen]
            ax.plot(d['year'], d['unmet_kh_households'] / 1e9, color=col, ls=ls, lw=2.0,
                    label=SCENARIO_LABEL[scen] if ax is axes[0] else None)
        ax.set_title(CLIMATE_LABEL[climate], fontsize=11.5, color=INK)
        ax.set_xlabel('Year')
    axes[0].set_ylabel('Remaining discomfort\n(billion household degree-hours per 5-yr period)')
    axes[0].legend(frameon=False, fontsize=9, loc='upper right')
    fig.suptitle('Heat endured: falls as adoption spreads; passive renovation lowers it on the way',
                 fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(os.path.join(out, 'discomfort_trajectories.png'), dpi=200)
    plt.close(fig)
    print('  discomfort_trajectories.png')


if __name__ == '__main__':
    main()
