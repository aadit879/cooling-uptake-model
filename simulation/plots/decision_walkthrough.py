"""One cohort, one year: the adoption decision with real numbers.
Presentation companion to model_flowchart.png.

Example cohort: 100 large pre-1980 MFH, mid income, private renters,
hot tract (ratio 1.15), year 2030, 12 buildings already equipped.
All values computed by the live model code.

Usage:  python plots/decision_walkthrough.py     (from simulation/)
Writes: simulation/plots/decision_walkthrough.png
"""

from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

INK, MUTED, SURFACE = '#1a1a1a', '#6b7280', '#fbfaf7'
GREY = '#9aa0a6'
C_IN = '#8a949c'    # data inputs
C_PHY = '#3d7ab5'   # climate / physics
C_BEH = '#1f4e79'   # behaviour (TPB)
C_INS = '#b05c20'   # institutions
C_STO = '#444444'   # stochastic realisation
C_FB = '#9a7b2d'    # feedback
FILL = {C_IN: '#eef0f2', C_PHY: '#ddeafa', C_BEH: '#dce6f2',
        C_INS: '#fae3d3', C_STO: '#e6e6e4', C_FB: '#f5ecd2'}

plt.rcParams.update({'figure.facecolor': SURFACE, 'savefig.facecolor': SURFACE,
                     'font.family': 'sans-serif', 'text.color': INK})

W, H = 0.26, 0.105


def box(ax, x, y, head, formula, value, color, w=W, h=H):
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h,
                 boxstyle='round,pad=0.003,rounding_size=0.010',
                 linewidth=1.6, edgecolor=color, facecolor=FILL[color]))
    ax.text(x, y + h*0.30, head, ha='center', va='center',
            fontsize=10, fontweight='bold', color=color)
    ax.text(x, y - h*0.02, formula, ha='center', va='center',
            fontsize=8.2, color=MUTED, style='italic')
    ax.text(x, y - h*0.31, value, ha='center', va='center',
            fontsize=9.5, fontweight='bold', color=INK)


def arrow(ax, p1, p2, color=GREY, lw=1.6):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle='-|>', mutation_scale=12,
                 linewidth=lw, color=color, shrinkA=1, shrinkB=1))


def seg(ax, pts, color=C_FB, lw=1.6):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle='round', zorder=1)


def main():
    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')

    fig.text(0.03, 0.975, 'The adoption decision, step by step',
             fontsize=17, fontweight='bold', va='top')
    fig.text(0.03, 0.937,
             'Worked example: 100 large pre-1980 apartment buildings, mid '
             'income, private renters, hot tract, year 2030.',
             fontsize=9.5, color=MUTED, va='top')

    xa, xm, xr = 0.18, 0.50, 0.82

    # ---- column heads: the three TPB drivers ------------------------------
    box(ax, xa, 0.845, 'Local climate',
        'tract ratio x citywide hot days', '1.15 x 35.4 = 40.7 days', C_IN)
    box(ax, xm, 0.845, 'Neighbour adoption',
        'own tract and adjacent tracts', 'r = 0.14 | 0.11', C_IN)
    box(ax, xr, 0.845, 'Household situation',
        'income class, tenure, prices', 'mid income, renter', C_IN)

    box(ax, xa, 0.705, 'Indoor overheating',
        '5RC physics, archetype curve', 'pressure = 1.68', C_PHY)

    box(ax, xa, 0.565, 'Attitude  A',
        r'$1-e^{-1.609\,(C\,+\,0.4\,p)}$', 'A = 0.80', C_BEH)
    box(ax, xm, 0.565, 'Social influence  SN',
        r'$\min[1,\ (0.7\,r + 0.3\,\bar r)\,/\,0.20]$', 'SN = 0.66', C_BEH)
    box(ax, xr, 0.565, 'Perceived control  PBC',
        'income x tenure x price index', 'PBC = 0.43', C_BEH)

    arrow(ax, (xa, 0.792), (xa, 0.758))
    arrow(ax, (xa, 0.652), (xa, 0.618))
    arrow(ax, (xm, 0.792), (xm, 0.618))
    arrow(ax, (xr, 0.792), (xr, 0.618))

    # ---- intention ---------------------------------------------------------
    box(ax, xm, 0.415, 'Intention  I',
        r'$0.25\,A + 0.55\,SN + 0.20\,PBC$', 'I = 0.65', C_BEH, w=0.34)
    arrow(ax, (xa, 0.512), (0.42, 0.468), color=C_BEH)
    arrow(ax, (xm, 0.512), (xm, 0.468), color=C_BEH)
    arrow(ax, (xr, 0.512), (0.58, 0.468), color=C_BEH)

    # ---- hazard + eligibility ---------------------------------------------
    box(ax, xm, 0.285, 'Annual adoption hazard',
        r'$p = I \times \lambda$,   $\lambda$ = 0.020 (calibrated)',
        'p = 1.3% per year', C_STO)
    box(ax, xa, 0.285, 'Eligible pool',
        r'(N $-$ equipped) x consent ceiling $\theta$',
        '88 x 0.84 = 74.1', C_INS)
    arrow(ax, (xm, 0.362), (xm, 0.338))

    # ---- realisation -------------------------------------------------------
    box(ax, xm, 0.145, 'Adopters this year',
        'Poisson(74.1 x 0.013 = 0.96)', '~1 building adopts', C_STO, w=0.30)
    arrow(ax, (xm, 0.232), (xm, 0.198))
    seg(ax, [(xa, 0.232), (xa, 0.145)], color=C_INS)
    arrow(ax, (xa, 0.145), (0.348, 0.145), color=C_INS)

    # ---- technology --------------------------------------------------------
    box(ax, xr, 0.145, 'Technology choice',
        'consent conditional cost logit', '78% portable | 22% split', C_INS,
        w=0.28)
    arrow(ax, (0.652, 0.145), (0.678, 0.145), color=C_STO)

    # ---- feedback loop along the left margin -------------------------------
    seg(ax, [(xm, 0.091), (xm, 0.042), (0.03, 0.042), (0.03, 0.925),
             (xm, 0.925)])
    arrow(ax, (xm, 0.925), (xm, 0.900), color=C_FB)
    ax.text(0.018, 0.47, 'next year: adopters raise the neighbour '
            'adoption rates', fontsize=8.6, color=C_FB, rotation=90,
            va='center', fontweight='bold')

    # ---- legend ------------------------------------------------------------
    items = ((C_IN, 'input data'),
             (C_PHY, 'building simulation (5RC)'),
             (C_BEH, 'household decision (TPB)'),
             (C_INS, 'tenure and cost rules'),
             (C_STO, 'random draw'),
             (C_FB, 'feedback to next year'))
    x0 = 0.03
    for c, t in items:
        ax.add_patch(FancyBboxPatch((x0, 0.000), 0.014, 0.016,
                     boxstyle='square,pad=0', linewidth=1.4,
                     edgecolor=c, facecolor=FILL[c]))
        ax.text(x0 + 0.021, 0.008, t, fontsize=8.2, va='center', color=MUTED)
        x0 += 0.026 + 0.0075 * len(t)

    out = Path(__file__).parent / 'decision_walkthrough.png'
    fig.savefig(out, dpi=200, bbox_inches='tight')
    print(f'saved: {out}')


if __name__ == '__main__':
    main()
