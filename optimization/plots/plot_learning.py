"""
Presentation figures for the optimization model with endogenous learning.

Reads a learning-run folder (default: newest *_learning under output/) and
writes into its plots/ subfolder:
    adoption_residential_nonres.png
    learning_time.png            (deployment + CAPEX over time, two panels)
    learning_curve.png           (CAPEX vs cumulative deployment, log-log)

    python plots/plot_learning.py [run_folder]
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

OUT_ROOT = Path(__file__).parent.parent / 'output'

INK = '#1a1a1a'
MUTED = '#555555'
GRID = '#e0e0e0'

TECH_COLORS = {
    'portable_ac': '#4269D0',
    'split_ac': '#EFB118',
    'central_ac': '#3CA951',
    'heat_pump': '#FF725C',
}
TECH_LABELS = {
    'portable_ac': 'Portable AC',
    'split_ac': 'Split AC',
    'central_ac': 'Central AC',
    'heat_pump': 'Heat pump',
}


def newest_learning_run():
    runs = [d for d in OUT_ROOT.iterdir() if d.is_dir() and d.name.endswith('_learning')]
    return max(runs, key=lambda d: d.stat().st_mtime)


def style(ax):
    ax.grid(axis='y', color=GRID, linewidth=0.7, zorder=0)
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    for s in ['left', 'bottom']:
        ax.spines[s].set_color('#cccccc')
    ax.tick_params(colors=MUTED, labelsize=9)


def main():
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else newest_learning_run()
    out_dir = run / 'plots'
    out_dir.mkdir(exist_ok=True)
    print(f'run: {run.name}')

    # ---- figure 1: adoption, residential vs non-residential ---------------
    summ = pd.read_csv(run / 'adoption_summary.csv')
    year_cols = [c for c in summ.columns if c.isdigit()]
    years = [int(c) for c in year_cols]
    summ['is_res'] = summ['building_category'].str.startswith(('SFH', 'MFH'))

    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    for is_res, label, color in [(True, 'Residential', '#4269D0'),
                                 (False, 'Non-residential', '#EFB118')]:
        sub = summ[summ['is_res'] == is_res]
        w = sub['total_stock']
        traj = [(sub[c] * w).sum() / w.sum() for c in year_cols]
        ax.plot(years, traj, color=color, linewidth=2, label=label)
        ax.annotate(f'{traj[-1]:.0f}%', (years[-1], traj[-1]),
                    textcoords='offset points', xytext=(6, -3),
                    fontsize=9, color=MUTED)

    ax.set_title('Cost-optimal adoption of active cooling (Vienna, ICHEC RCP8.5)',
                 fontsize=13, color=INK, loc='left', pad=12)
    ax.set_xlabel('Year', fontsize=10, color=MUTED)
    ax.set_ylabel('Buildings with cooling (%, stock-weighted)', fontsize=10, color=MUTED)
    ax.set_ylim(0, 105)
    ax.set_xlim(min(years), max(years) + 4)
    ax.legend(frameon=False, fontsize=9, loc='lower right')
    style(ax)
    fig.tight_layout()
    f = out_dir / 'adoption_residential_nonres.png'
    fig.savefig(f)
    print(f'saved: {f}')

    # ---- learning data ------------------------------------------------------
    capex = pd.read_csv(run / 'capex_trajectory.csv').set_index('technology')
    deploy = pd.read_csv(run / 'deployment_trajectory.csv').set_index('technology')
    ycols = [c for c in capex.columns]
    yrs = [int(c) for c in ycols]

    # ---- figure 2: two panels over time ------------------------------------
    fig2, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7.5), dpi=150, sharex=True)

    for tech in TECH_COLORS:
        if tech in deploy.index:
            ax1.plot(yrs, deploy.loc[tech, ycols] / 1e3, color=TECH_COLORS[tech],
                     linewidth=2, label=TECH_LABELS[tech])
    ax1.set_title('Endogenous learning: deployment drives costs',
                  fontsize=13, color=INK, loc='left', pad=12)
    ax1.set_ylabel('Cumulative units deployed (thousand)', fontsize=10, color=MUTED)
    ax1.legend(frameon=False, fontsize=9, loc='upper left')
    style(ax1)

    for tech in TECH_COLORS:
        if tech in capex.index:
            ax2.plot(yrs, capex.loc[tech, ycols], color=TECH_COLORS[tech],
                     linewidth=2, label=TECH_LABELS[tech])
            ax2.annotate(f"€{capex.loc[tech, ycols[-1]]:,.0f}",
                         (yrs[-1], capex.loc[tech, ycols[-1]]),
                         textcoords='offset points', xytext=(6, -3),
                         fontsize=8.5, color=MUTED)
    ax2.set_ylabel('System CAPEX (EUR)', fontsize=10, color=MUTED)
    ax2.set_xlabel('Year', fontsize=10, color=MUTED)
    ax2.set_xlim(min(yrs), max(yrs) + 6)
    style(ax2)

    fig2.tight_layout()
    f2 = out_dir / 'learning_time.png'
    fig2.savefig(f2)
    print(f'saved: {f2}')

    # ---- figure 3: classic learning curve (log-log) ------------------------
    fig3, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    for tech in TECH_COLORS:
        if tech in capex.index and tech in deploy.index:
            x = deploy.loc[tech, ycols].astype(float)
            y = capex.loc[tech, ycols].astype(float)
            mask = x > 0
            ax.plot(x[mask], y[mask], color=TECH_COLORS[tech], linewidth=2,
                    marker='o', markersize=4, label=TECH_LABELS[tech])
    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.set_title('Learning curves: CAPEX vs cumulative deployment',
                 fontsize=13, color=INK, loc='left', pad=12)
    ax.set_xlabel('Cumulative units deployed (log)', fontsize=10, color=MUTED)
    ax.set_ylabel('System CAPEX, EUR (log)', fontsize=10, color=MUTED)
    ax.legend(frameon=False, fontsize=9, loc='lower left')
    ax.grid(True, which='both', color=GRID, linewidth=0.5, zorder=0)
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=9)

    fig3.tight_layout()
    f3 = out_dir / 'learning_curve.png'
    fig3.savefig(f3)
    print(f'saved: {f3}')


if __name__ == '__main__':
    main()
