"""Figure 12: evolution of the building stock and its income composition.

Left panel: dwelling stock over time - the frozen 2019 inventory plus the
cumulative new-construction additions (from dwellings_total).
Right panel: income shares of the BUILDING stock, reconstructed from the run
outputs: initial mix from tract_model_input.csv x the tract income rule
(low = pN_NetIncLow_19, remainder 60/40 mid/high); per year, new buildings
enter with the citywide initial mix (approximation) and income_migrated
buildings move low -> mid/high (60/40, exact per the model rule).

Usage:  python plots/12_plot_stock_income.py [run_dir]
        run_dir defaults to the latest run in output/run_in/.
PNG written to <run_dir>/plots/fig12_stock_income.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

BLUE, ORANGE, GREEN = '#2a78d6', '#eb6834', '#2e9e62'
INK, MUTED, GRID, SURFACE = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb'

plt.rcParams.update({
    'figure.facecolor': SURFACE, 'axes.facecolor': SURFACE,
    'savefig.facecolor': SURFACE, 'font.family': 'sans-serif',
    'font.size': 10, 'text.color': INK, 'axes.edgecolor': MUTED,
    'axes.labelcolor': INK, 'xtick.color': MUTED, 'ytick.color': MUTED,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.8,
    'axes.axisbelow': True, 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.spines.left': False,
    'legend.frameon': False,
})

MIGRATE_HIGH = 0.40  # migrants split 60/40 mid/high (model rule)


def initial_income_mix():
    """Citywide building-stock income shares at creation (tract rule:
    low = pN_NetIncLow_19/100, remainder 60% mid / 40% high)."""
    t = pd.read_csv(SIM_DIR.parent / 'Geodaten' / 'processed_files'
                    / 'tract_model_input.csv').dropna(subset=['pN_NetIncLow_19'])
    w = t['total_res']
    p_low = (t['pN_NetIncLow_19'] / 100).clip(0, 1)
    low = (w * p_low).sum() / w.sum()
    mid = (w * (1 - p_low) * 0.6).sum() / w.sum()
    return low, mid, 1 - low - mid


def main():
    if len(sys.argv) > 1:
        run_dir = Path(sys.argv[1])
    else:
        # Accept both layouts: a flat run folder holding the CSVs directly,
        # and a scenario batch (<date>/ICHEC_RCP45/...). In a batch the
        # BASELINE scenario supplies the data but the figures go to the
        # batch-level plots/ folder, like the 2026-09-13 layout.
        base = SIM_DIR / 'output' / 'run_in'
        candidates = [p for p in base.iterdir()
                      if p.is_dir() and (p / 'sim_yearly_results.csv').exists()]
        candidates += [p / 'ICHEC_RCP45' for p in base.iterdir()
                       if (p / 'ICHEC_RCP45' / 'sim_yearly_results.csv').exists()]
        run_dir = max(candidates,
                      key=lambda p: (p / 'sim_yearly_results.csv').stat().st_mtime)
    # batch layout -> batch-level plots/; flat layout -> own plots/
    out = (run_dir.parent if run_dir.name == 'ICHEC_RCP45' else run_dir) / 'plots'
    out.mkdir(exist_ok=True)

    y = pd.read_csv(run_dir / 'sim_yearly_results.csv')

    # --- income composition reconstruction (buildings) ---
    s_low, s_mid, s_high = initial_income_mix()
    n0 = y.total_buildings.iloc[0]
    low, mid, high = s_low * n0, s_mid * n0, s_high * n0
    shares = []
    for _, r in y.iterrows():
        nb = r.get('newbuild_added', 0) or 0
        mig = r.get('income_migrated', 0) or 0
        low += nb * s_low - mig
        mid += nb * s_mid + mig * (1 - MIGRATE_HIGH)
        high += nb * s_high + mig * MIGRATE_HIGH
        tot = low + mid + high
        shares.append((r.year, low / tot, mid / tot, high / tot))
    sh = pd.DataFrame(shares, columns=['year', 'low', 'mid', 'high'])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))

    # --- left: dwelling stock ---
    base = y.dwellings_total.iloc[0] / 1e6
    total = y.dwellings_total / 1e6
    ax1.fill_between(y.year, 0, base, color=MUTED, alpha=0.35,
                     label='existing stock (2019 inventory)')
    ax1.fill_between(y.year, base, total, color=GREEN, alpha=0.75,
                     label='new construction (2025+)')
    ax1.set_ylabel('dwellings (million)')
    ax1.set_ylim(0, total.max() * 1.1)
    ax1.set_xlim(2010, 2050)
    ax1.axvline(2025, color=MUTED, linewidth=1, linestyle=':')
    ax1.set_title('Dwelling stock', loc='left', fontweight='bold')
    ax1.legend(loc='lower right', fontsize=8)
    ax1.annotate(f'{total.iloc[-1]:.2f}M', (2050, total.iloc[-1]),
                 xytext=(-2, 4), textcoords='offset points',
                 color=GREEN, fontsize=9, fontweight='bold', ha='right')

    # --- right: income shares of the building stock ---
    ax2.stackplot(sh.year, sh.low, sh.mid, sh.high,
                  colors=[BLUE, ORANGE, GREEN], alpha=0.8,
                  labels=['low income', 'mid income', 'high income'])
    ax2.set_ylabel('share of building stock')
    ax2.set_ylim(0, 1)
    ax2.set_xlim(2010, 2050)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    ax2.axvline(2026, color=MUTED, linewidth=1, linestyle=':')
    ax2.set_title('Income composition (SSP2 income growth)',
                  loc='left', fontweight='bold')
    ax2.legend(loc='upper right', fontsize=8)
    for name, v0, v1 in [('low', sh.low.iloc[0], sh.low.iloc[-1])]:
        ax2.text(2011, v0 / 2, f'{v0:.0%}', color='white', fontsize=9,
                 fontweight='bold')
        ax2.text(2046, v1 / 2, f'{v1:.0%}', color='white', fontsize=9,
                 fontweight='bold')

    fig.tight_layout()
    path = out / 'fig12_stock_income.png'
    fig.savefig(path, dpi=200, bbox_inches='tight')
    print(f'saved: {path}')


if __name__ == '__main__':
    main()
