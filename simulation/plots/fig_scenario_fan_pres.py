"""Fan of adoption trajectories from the scenario grid.

Reads scenario_grid_yearly_series.csv (written continuously by
sweep_scenarios.py, so this can be run before the sweep finishes and will
plot whatever is there).

Three panels, adoption share vs year:

  a  baseline, lambda ramp x1 / x2 / x3 / x4      the market-pace fan
  b  single parameters at x2 (at their best ramp) the parameter spread
  c  combined settings (all x2, all x3, gamma x3) the upper envelope

RCP4.5 solid, RCP8.5 dashed in the same colour. Observed anchors as black
dots in every panel. One colour per scenario, same in both climates.

Output: fig_scenario_fan.png next to this script.

Usage:  python plots/fig_scenario_fan.py        (from simulation/)
"""
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import sys
sys.path.insert(0, str(Path(__file__).parent))
from paper_style import BLUE, RED, ORANGE, INK, MUTED  # noqa: E402

HERE = Path(__file__).parent
SRC = HERE.parent / 'scenario_grid_yearly_series.csv'
OUT = HERE / 'fig_scenario_fan_pres.png'

OBSERVED = {2012: 1.8, 2020: 5.3, 2022: 7.8, 2024: 10.0}

COLOURS = [BLUE, ORANGE, '#2f7d5a', RED, '#6a4c93', '#8a6d3b', MUTED]


def panel(ax, df, keys, title):
    """keys: list of (scenario, lambda_ramp, label)."""
    for i, (scen, ramp, label) in enumerate(keys):
        c = COLOURS[i % len(COLOURS)]
        for climate, style in (('RCP45', '-'), ('RCP85', '--')):
            d = df[(df.scenario == scen) & (df.lambda_ramp == ramp)
                   & (df.climate == climate)].sort_values('year')
            if d.empty:
                continue
            ax.plot(d.year, d.rate_pct, style, color=c, lw=2.2 if style == '-' else 1.4,
                    alpha=1.0 if style == '-' else 0.65,
                    label=label if climate == 'RCP45' else None)
    ax.scatter(list(OBSERVED), list(OBSERVED.values()), s=38, color=INK,
               zorder=5, label='observed')
    ax.axvline(2025, color=MUTED, lw=0.9, ls=':')
    ax.set_title(title, fontsize=14, loc='left', fontweight='bold')
    ax.set_xlim(2010, 2050)
    ax.set_ylim(0, 76)
    ax.grid(True, axis='both', alpha=0.22)
    ax.legend(fontsize=10.5, frameon=False, loc='upper left')


def main():
    df = pd.read_csv(SRC)
    have = set(zip(df.scenario, df.lambda_ramp))
    print(f'{len(have)} scenario/ramp combinations available')

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.8), sharey=True)

    panel(axes[0], df,
          [('baseline', 1, 'market pace x1'),
           ('baseline', 2, 'x2 by 2050'),
           ('baseline', 3, 'x3 by 2050'),
           ('baseline', 4, 'x4 by 2050')],
          'a   market pace alone')

    panel(axes[1], df,
          [('baseline', 2, 'baseline x2'),
           ('gamma x3', 3, 'climate response x3, pace x3'),
           ('all x2', 2, 'all parameters x2'),
           ('all x3', 3, 'all parameters x3, pace x3')],
          'b   with behavioural and climate shifts')

    axes[0].set_ylabel('dwellings with active cooling (%)', fontsize=13)
    for ax in axes:
        ax.set_xlabel('year', fontsize=13)
    fig.suptitle('Adoption trajectory space (solid RCP4.5, dashed RCP8.5)', fontsize=14, y=1.02)
    fig.tight_layout()
    fig.savefig(OUT, dpi=180, bbox_inches='tight')
    print('saved:', OUT)


if __name__ == '__main__':
    main()
