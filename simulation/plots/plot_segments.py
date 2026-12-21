"""
Citywide adoption by income and ownership, plus the adoption gaps over time.

Reads the newest run in output/run_in/ (or a folder given as argument) and
writes into its plots/ subfolder:
    segments_adoption.png   (two panels: income classes, ownership groups)
    adoption_gaps.png       (high-low income gap, owner-renter gap)

    python plots/plot_segments.py [run_folder]
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

RUN_DIR = Path(__file__).parent.parent / 'output' / 'run_in'

INK = '#1a1a1a'
MUTED = '#555555'
GRID = '#e0e0e0'

# income: one hue, light -> dark (ordered magnitude)
INCOME_COLORS = {'low': '#9EBCF0', 'mid': '#5B84D9', 'high': '#1F4BA8'}
# ownership: categorical hues
OWN_COLORS = {'owner': '#4269D0', 'renter': '#EFB118', 'social': '#3CA951'}
OWN_LABELS = {'owner': 'Owner', 'renter': 'Private renter', 'social': 'Social housing'}


def newest_run():
    runs = [d for d in RUN_DIR.iterdir() if d.is_dir()]
    return max(runs, key=lambda d: d.stat().st_mtime)


def style(ax):
    ax.set_ylim(0, 100)
    ax.grid(axis='y', color=GRID, linewidth=0.7, zorder=0)
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    for s in ['left', 'bottom']:
        ax.spines[s].set_color('#cccccc')
    ax.tick_params(colors=MUTED, labelsize=9)


def main():
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else newest_run()
    y = pd.read_csv(run / 'sim_yearly_results.csv')
    out_dir = run / 'plots'
    out_dir.mkdir(exist_ok=True)
    years = y['year']

    # ---- figure 1: two panels ---------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=150, sharey=True)

    for key in ['low', 'mid', 'high']:
        r = 100 * y[f'adoption_rate_{key}']
        ax1.plot(years, r, color=INCOME_COLORS[key], linewidth=2,
                 label=key.capitalize() + ' income')
        ax1.annotate(f'{r.iloc[-1]:.0f}%', (years.iloc[-1], r.iloc[-1]),
                     textcoords='offset points', xytext=(6, -3),
                     fontsize=9, color=MUTED)
    ax1.set_title('By income class', fontsize=12, color=INK, loc='left')
    ax1.set_ylabel('Share of buildings with cooling (%)', fontsize=10, color=MUTED)
    ax1.legend(frameon=False, fontsize=9, loc='upper left')

    for key in ['owner', 'renter', 'social']:
        r = 100 * y[f'adoption_rate_{key}']
        ax2.plot(years, r, color=OWN_COLORS[key], linewidth=2, label=OWN_LABELS[key])
        ax2.annotate(f'{r.iloc[-1]:.0f}%', (years.iloc[-1], r.iloc[-1]),
                     textcoords='offset points', xytext=(6, -3),
                     fontsize=9, color=MUTED)
    ax2.set_title('By ownership', fontsize=12, color=INK, loc='left')
    ax2.legend(frameon=False, fontsize=9, loc='upper left')

    for ax in (ax1, ax2):
        style(ax)
        ax.set_xlim(years.min(), years.max() + 3)
        ax.set_xlabel('Year', fontsize=10, color=MUTED)

    fig.suptitle('Vienna: adoption of active cooling by segment',
                 fontsize=13, color=INK, x=0.01, ha='left')
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    f1 = out_dir / 'segments_adoption.png'
    fig.savefig(f1)
    print(f'saved: {f1}')

    # ---- figure 2: gaps ----------------------------------------------------
    fig2, ax = plt.subplots(figsize=(9, 5), dpi=150)
    gap_inc = 100 * (y['adoption_rate_high'] - y['adoption_rate_low'])
    gap_own = 100 * (y['adoption_rate_owner'] - y['adoption_rate_renter'])

    ax.plot(years, gap_inc, color='#1F4BA8', linewidth=2, label='High minus low income')
    ax.plot(years, gap_own, color='#EFB118', linewidth=2, label='Owner minus private renter')

    for series in (gap_inc, gap_own):
        i = series.idxmax()
        ax.annotate(f'{series[i]:.0f} pp', (years[i], series[i]),
                    textcoords='offset points', xytext=(0, 8),
                    ha='center', fontsize=9, color=MUTED)

    ax.set_title('Adoption gaps over time', fontsize=13, color=INK, loc='left', pad=12)
    ax.set_xlabel('Year', fontsize=10, color=MUTED)
    ax.set_ylabel('Gap in adoption rate (percentage points)', fontsize=10, color=MUTED)
    ax.set_xlim(years.min(), years.max())
    ax.set_ylim(0, max(gap_inc.max(), gap_own.max()) * 1.2)
    ax.grid(axis='y', color=GRID, linewidth=0.7, zorder=0)
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    for s in ['left', 'bottom']:
        ax.spines[s].set_color('#cccccc')
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.legend(frameon=False, fontsize=9, loc='upper left')

    fig2.tight_layout()
    f2 = out_dir / 'adoption_gaps.png'
    fig2.savefig(f2)
    print(f'saved: {f2}')


if __name__ == '__main__':
    main()
