"""Paper figure: policy decomposition waterfall, 2050, baseline climate.

Panel a: dwelling adoption rate. Panel b: endured heat per dwelling.
Bars: base, the three individual policy levers, their interaction, and the
combined package. The market maturation scenario is shown as a separate
reference marker in panel a (not a policy instrument).

Usage:  python plots/fig_paper_policy_waterfall.py
"""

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
    'xtick.labelsize': 13, 'ytick.labelsize': 14,
    'axes.labelsize': 15,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.spines.left': False,
    'axes.edgecolor': '#555555', 'axes.linewidth': 1.0,
    'ytick.left': False,
})

GREEN, RED, GREY, BLUE = '#2a9d8f', '#d55e00', '#999999', '#0072B2'


def waterfall(ax, base, steps, total, unit, ylim):
    """steps: list of (label, delta). Draws base bar, floating deltas,
    interaction, and the combined total."""
    labels = ['base'] + [l for l, _ in steps] + ['interaction', 'combined']
    deltas = [d for _, d in steps]
    inter = total - base - sum(deltas)

    level = base
    ax.bar(0, base, width=0.6, color=GREY)
    ax.text(0, base + ylim * 0.012, f'{base:.1f}', ha='center', fontsize=13,
            fontweight='bold')
    x = 1
    for _, d in steps + [('interaction', inter)]:
        color = GREEN if d < 0 else RED
        if unit == 'pp':
            color = GREEN if d > 0 else RED
        ax.bar(x, d, bottom=level, width=0.6, color=color)
        ax.text(x, level + d + (ylim * 0.012 if d >= 0 else -ylim * 0.045),
                f'{d:+.1f}', ha='center', fontsize=12.5)
        level += d
        x += 1
    ax.bar(x, total, width=0.6, color='#444444')
    ax.text(x, total + ylim * 0.012, f'{total:.1f}', ha='center', fontsize=13,
            fontweight='bold')
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels)
    ax.set_ylim(0, ylim)
    ax.grid(axis='y', color='#e6e6e6', lw=0.9)
    ax.set_axisbelow(True)


def main():
    df = pd.read_csv('output/policies/policy_comparison_2050.csv', index_col=0)
    b, p1, p2, p4, p6, p3 = (df.loc[k] for k in
                             ['base', 'P1_consent', 'P2_subsidy', 'P4_shading',
                              'P6_combined', 'P3_market'])

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.4))

    waterfall(axes[0], b.adopt,
              [('consent\nreform', p1.adopt - b.adopt),
               ('subsidy', p2.adopt - b.adopt),
               ('shading', p4.adopt - b.adopt)],
              p6.adopt, 'pp', 48)
    axes[0].set_ylabel('dwellings with active cooling in 2050 (%)')
    axes[0].axhline(p3.adopt, color=BLUE, lw=1.6, ls=(0, (4, 3)))
    axes[0].text(0.02, p3.adopt + 0.6, f'market maturation scenario: {p3.adopt:.1f}',
                 color=BLUE, fontsize=12)

    waterfall(axes[1], b.kh / 1000,
              [('consent\nreform', (p1.kh - b.kh) / 1000),
               ('subsidy', (p2.kh - b.kh) / 1000),
               ('shading', (p4.kh - b.kh) / 1000)],
              p6.kh / 1000, 'kh', 8)
    axes[1].set_ylabel('endured heat in 2050 (1,000 Kh per dwelling)')

    for ax, tag in zip(axes, ['a', 'b']):
        ax.text(-0.06, 1.04, tag, transform=ax.transAxes, fontsize=19,
                fontweight='bold', va='bottom')

    out = Path('output/policies/fig_paper_policy_waterfall.png')
    fig.tight_layout()
    fig.savefig(out, dpi=300)
    print('saved:', out)


if __name__ == '__main__':
    main()
