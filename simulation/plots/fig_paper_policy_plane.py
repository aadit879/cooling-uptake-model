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
LABELS = {'P1_consent': 'consent reform', 'P2_subsidy': 'subsidy',
          'P3_market': 'market scenario', 'P4_shading': 'shading',
          'P5_targeted': 'targeted', 'P6_combined': 'combined'}
COLORS = {'P1_consent': '#0072B2', 'P2_subsidy': '#56B4E9',
          'P3_market': '#999999', 'P4_shading': '#009E73',
          'P5_targeted': '#D55E00', 'P6_combined': '#1a1a1a'}


def main():
    df = pd.read_csv(SIM / 'output/policies/policy_comparison_2050.csv', index_col=0)
    base = df.loc['base']

    fig, ax = plt.subplots(figsize=(8.6, 6))
    ax.axhline(0, color='#cccccc', lw=1)
    ax.axvline(0, color='#cccccc', lw=1)
    for pol, lab in LABELS.items():
        dx = df.loc[pol, 'adopt'] - base.adopt
        dy = (df.loc[pol, 'kh'] - base.kh) / 1000
        ax.scatter(dx, dy, s=140, color=COLORS[pol], zorder=3)
        off = {'P1_consent': (0.25, 0.02), 'P2_subsidy': (0.25, 0.02),
               'P3_market': (-0.3, 0.05), 'P4_shading': (0.25, 0.0),
               'P5_targeted': (-0.25, 0.0), 'P6_combined': (0.25, 0.0)}[pol]
        ha = 'right' if pol in ('P3_market', 'P5_targeted') else 'left'
        ax.text(dx + off[0], dy + off[1], lab, fontsize=13, ha=ha,
                va='center', color=COLORS[pol])
    ax.set_xlabel('change in adoption 2050 (percentage points)')
    ax.set_ylabel('change in endured heat 2050 (1,000 Kh per dwelling)')
    ax.grid(color='#eeeeee', lw=0.8)
    ax.set_axisbelow(True)

    out = SIM / 'output/policies/fig_paper_policy_plane.png'
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print('saved:', out)


if __name__ == '__main__':
    main()
