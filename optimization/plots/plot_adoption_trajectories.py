"""Adoption trajectories - three variants to choose from.

    python plots/plot_adoption_trajectories.py [batch_dir]

Writes into <batch>/plots/:
  adoption_single_climate.png   one climate, no-passive vs passive, observed points,
                                day-one gap annotated        -> presentation candidate
  adoption_all_climates.png     3 panels x 5 scenarios       -> paper / appendix
  adoption_climate_band.png     no-passive only, band across climate models
                                                             -> presentation candidate
"""

import os
import sys

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, residential_adoption, out_dir, INK, SEC,
                        OBS_YEARS, OBS_VALS, SCENARIO_LABEL, SCENARIO_STYLE,
                        CLIMATE_LABEL, C_NONE)

CLIMATES = ['ICHEC_RCP45', 'ICHEC_RCP85', 'MOHC_RCP85']   # overridden per batch in main()
SCENARIOS = ['none', 'low', 'high', 'low_ren03', 'high_ren03']


def single_climate(batch, out, climate='ICHEC_RCP45', scenarios=('none', 'high_ren03')):
    fig, ax = plt.subplots(figsize=(10, 6))
    clean(ax, axis='both')
    for scen in scenarios:
        col, ls = SCENARIO_STYLE[scen]
        y, v = residential_adoption(os.path.join(batch, f'{climate}_{scen}'))
        ax.plot(y, v, color=col, ls=ls, lw=3.0, label=SCENARIO_LABEL[scen])
    ax.plot(OBS_YEARS, OBS_VALS, 'o', color=INK, ms=10, label='Historical observed data')

    ax.set_xlabel('Year', fontsize=18)
    ax.set_ylabel('Residential buildings with cooling (%)', fontsize=18)
    ax.set_ylim(0, 105)
    ax.tick_params(labelsize=19)
    ax.legend(frameon=False, fontsize=17, loc='upper left', bbox_to_anchor=(0.02, 0.98))
    ax.set_title('Cost-optimal cooling adoption', fontsize=20, color=INK, loc='left')
    ax.set_xlim(2010, 2081)
    ax.margins(x=0)
    ax.spines['left'].set_position(('data', 2010))
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'adoption_single_climate.png'), dpi=200)
    plt.close(fig)
    print('  adoption_single_climate.png')


def all_climates(batch, out):
    fig, axes = plt.subplots(1, len(CLIMATES), figsize=(4.6 * len(CLIMATES), 5), sharey=True, squeeze=False)
    axes = axes[0]
    for ax, climate in zip(axes, CLIMATES):
        clean(ax, axis='both')
        for scen in SCENARIOS:
            path = os.path.join(batch, f'{climate}_{scen}')
            if not os.path.exists(os.path.join(path, 'adoption_summary.csv')):
                continue
            col, ls = SCENARIO_STYLE[scen]
            y, v = residential_adoption(path)
            ax.plot(y, v, color=col, ls=ls, lw=2.0,
                    label=SCENARIO_LABEL[scen] if ax is axes[0] else None)
        ax.plot(OBS_YEARS, OBS_VALS, 'o', color=INK, ms=6,
                label='Observed' if ax is axes[0] else None)
        ax.set_title(CLIMATE_LABEL[climate], fontsize=11.5, color=INK)
        ax.set_xlabel('Year')
    axes[0].set_ylabel('Residential buildings with cooling (%)')
    axes[0].set_ylim(0, 105)
    axes[0].legend(frameon=False, fontsize=9, loc='upper left')
    fig.suptitle('Cost-optimal adoption across climate and passive scenarios', fontsize=13, x=0.01, ha='left')
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(os.path.join(out, 'adoption_all_climates.png'), dpi=200)
    plt.close(fig)
    print('  adoption_all_climates.png')


def climate_band(batch, out, scen='none'):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    clean(ax, axis='both')
    curves = {}
    for climate in CLIMATES:
        y, v = residential_adoption(os.path.join(batch, f'{climate}_{scen}'))
        curves[climate] = (y, np.array(v))
    years = curves[CLIMATES[0]][0]
    stack = np.vstack([curves[c][1] for c in CLIMATES])
    ax.fill_between(years, stack.min(axis=0), stack.max(axis=0), color=C_NONE, alpha=0.18,
                    label='range across climate models')
    for climate in CLIMATES:
        y, v = curves[climate]
        ax.plot(y, v, lw=2.2, label=CLIMATE_LABEL[climate])
    ax.plot(OBS_YEARS, OBS_VALS, 'o', color=INK, ms=8, label='Observed ownership')
    ax.set_xlabel('Year')
    ax.set_ylabel('Residential buildings with cooling (%)')
    ax.set_ylim(0, 105)
    ax.legend(frameon=False, fontsize=10.5, loc='lower right')
    ax.set_title('Climate scenario sets the pace, not the destination', fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'adoption_climate_band.png'), dpi=200)
    plt.close(fig)
    print('  adoption_climate_band.png')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    global CLIMATES
    CLIMATES = available_climates(batch)
    out = out_dir(batch)
    print(f'writing to {out}/')
    single_climate(batch, out)
    all_climates(batch, out)
    climate_band(batch, out)


if __name__ == '__main__':
    main()
