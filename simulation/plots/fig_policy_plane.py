"""Paper figure 4.1.5: policy plane, change in adoption vs endured heat."""

from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams.update({
    'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'text.color': '#111111', 'axes.labelcolor': '#111111',
    'xtick.color': '#333333', 'ytick.color': '#333333',
    'xtick.labelsize': 13, 'ytick.labelsize': 13,
    'axes.labelsize': 14.5,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.edgecolor': '#555555', 'axes.linewidth': 1.0,
})

SIM = Path(__file__).parent.parent
ROOT = Path(__file__).resolve().parents[2]
LABELS = {'consent_reform': 'consent reform', 'purchase_subsidy': 'subsidy',
          'market_development': 'market scenario', 'shading_programme': 'shading',
          'targeted_programme': 'targeted', 'combined_programme': 'combined'}
COLORS = {'consent_reform': '#0072B2', 'purchase_subsidy': '#56B4E9',
          'market_development': '#999999', 'shading_programme': '#009E73',
          'targeted_programme': '#D55E00', 'combined_programme': '#1a1a1a'}


def main():
    df = pd.read_csv(ROOT / 'results/policies/policy_comparison_2050.csv', index_col=0)
    base = df.loc['base']

    fig, ax = plt.subplots(figsize=(8.6, 6))
    ax.axhline(0, color='#cccccc', lw=1)
    ax.axvline(0, color='#cccccc', lw=1)
    for pol, lab in LABELS.items():
        dx = df.loc[pol, 'adopt'] - base.adopt
        dy = (df.loc[pol, 'kh'] - base.kh) / 1000
        ax.scatter(dx, dy, s=140, color=COLORS[pol], zorder=3)
        off = {'consent_reform': (0.25, 0.02), 'purchase_subsidy': (0.25, 0.02),
               'market_development': (-0.3, 0.05), 'shading_programme': (0.25, 0.0),
               'targeted_programme': (-0.25, 0.0), 'combined_programme': (0.25, 0.0)}[pol]
        ha = 'right' if pol in ('market_development', 'targeted_programme') else 'left'
        ax.text(dx + off[0], dy + off[1], lab, fontsize=13, ha=ha,
                va='center', color=COLORS[pol])
    ax.set_xlabel('change in adoption 2050 (percentage points)')
    ax.set_ylabel('change in endured heat 2050 (1,000 Kh per dwelling)')
    ax.grid(color='#eeeeee', lw=0.8)
    ax.set_axisbelow(True)

    out = ROOT / 'figures' / 'fig_policy_plane.png'
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print('saved:', out)


if __name__ == '__main__':
    main()
