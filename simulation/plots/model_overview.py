"""System-level overview of the simulation model - same visual language as
decision_walkthrough.png (which zooms into one cohort-year).

Usage:  python plots/model_overview.py     (from simulation/)
Writes: simulation/plots/model_overview.png
"""

from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

INK, MUTED, SURFACE = '#1a1a1a', '#6b7280', '#fbfaf7'
GREY = '#9aa0a6'
C_IN = '#8a949c'
C_PHY = '#3d7ab5'
C_BEH = '#1f4e79'
C_INS = '#b05c20'
C_STO = '#444444'
C_FB = '#9a7b2d'
C_OUT = '#2e6e4e'
FILL = {C_IN: '#eef0f2', C_PHY: '#ddeafa', C_BEH: '#dce6f2',
        C_INS: '#fae3d3', C_STO: '#e6e6e4', C_FB: '#f5ecd2',
        C_OUT: '#ddefe5'}

plt.rcParams.update({'figure.facecolor': SURFACE, 'savefig.facecolor': SURFACE,
                     'font.family': 'sans-serif', 'text.color': INK})


def box(ax, x, y, w, h, head, sub, color, fs=13, fs_sub=11):
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h,
                 boxstyle='round,pad=0.003,rounding_size=0.010',
                 linewidth=1.6, edgecolor=color, facecolor=FILL[color]))
    ax.text(x, y + h*0.22, head, ha='center', va='center',
            fontsize=fs, fontweight='bold', color=color)
    ax.text(x, y - h*0.20, sub, ha='center', va='center',
            fontsize=fs_sub, color=MUTED, linespacing=1.45)


def arrow(ax, p1, p2, color=GREY, lw=1.7):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle='-|>', mutation_scale=13,
                 linewidth=lw, color=color, shrinkA=1, shrinkB=1))


def main():
    fig, ax = plt.subplots(figsize=(15, 8.2))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')


    # ---- INPUTS (left) ----------------------------------------------------
    ax.text(0.135, 0.845, 'I N P U T S', fontsize=12, fontweight='bold',
            color=MUTED, ha='center')
    box(ax, 0.135, 0.735, 0.225, 0.125, 'Building stock',
        'register: 110,697 buildings,\n1,292 tracts, type, age', C_IN)
    box(ax, 0.135, 0.575, 0.225, 0.125, 'Socio-economics',
        'income and tenure\nper tract (census)', C_IN)
    box(ax, 0.135, 0.415, 0.225, 0.125, 'Climate',
        'observed weather 2010-25,\nRCP4.5 / RCP8.5 to 2050', C_IN)
    box(ax, 0.135, 0.255, 0.225, 0.125, 'Building physics',
        '5RC overheating and demand\ncurves per archetype', C_PHY)
    box(ax, 0.135, 0.095, 0.225, 0.125, 'Equipment costs',
        'learning-curve price paths\nshared with the optimization', C_INS)

    for y in (0.735, 0.575, 0.415, 0.255, 0.095):
        arrow(ax, (0.249, y), (0.305, y))

    # ---- ANNUAL LOOP (middle container) -----------------------------------
    ax.add_patch(FancyBboxPatch((0.315, 0.045), 0.36, 0.82,
                 boxstyle='round,pad=0.004,rounding_size=0.014',
                 linewidth=1.4, edgecolor=GREY, facecolor='white'))
    ax.text(0.495, 0.825, 'A N N U A L   L O O P   2010 - 2050',
            fontsize=12, fontweight='bold', color=MUTED, ha='center')

    box(ax, 0.47, 0.70, 0.27, 0.135, 'Behavioural intention',
        'TPB:  I = 0.25 A + 0.55 SN + 0.20 PBC\n'
        'heat, neighbours, income, prices', C_BEH)
    box(ax, 0.47, 0.525, 0.27, 0.12, 'Tenure consent',
        'landlord ceiling on fixed installs,\nportable fallback', C_INS)
    box(ax, 0.47, 0.355, 0.27, 0.12, 'Adoption draw',
        'Poisson hazard, scale calibrated\non observed 2012-2024', C_STO)
    box(ax, 0.47, 0.185, 0.27, 0.12, 'Technology choice',
        'consent-conditional cost logit;\nexpiry and replacement', C_INS)

    arrow(ax, (0.47, 0.632), (0.47, 0.586))
    arrow(ax, (0.47, 0.464), (0.47, 0.416))
    arrow(ax, (0.47, 0.294), (0.47, 0.246))

    # feedback inside the loop
    ax.plot([0.47, 0.47, 0.648, 0.648], [0.124, 0.085, 0.085, 0.70],
            color=C_FB, lw=1.7)
    arrow(ax, (0.648, 0.70), (0.606, 0.70), color=C_FB)
    ax.text(0.662, 0.39, 'adopters raise next year\'s social influence',
            fontsize=11, color=C_FB, rotation=90, va='center',
            fontweight='bold')

    # ---- OUTPUTS (right) ---------------------------------------------------
    ax.text(0.845, 0.845, 'O U T P U T S', fontsize=12, fontweight='bold',
            color=MUTED, ha='center')
    box(ax, 0.845, 0.72, 0.235, 0.14, 'Adoption',
        'by tract, income class,\ntenure; 2010-2050', C_OUT)
    box(ax, 0.845, 0.545, 0.235, 0.14, 'Technology and energy',
        'appliance mix, cooling\nelectricity', C_OUT)
    box(ax, 0.845, 0.37, 0.235, 0.14, 'Residual discomfort',
        'degree-hours above 26 C\nfor the non-cooled', C_OUT)
    box(ax, 0.845, 0.16, 0.235, 0.165, 'Gap to cost optimum',
        'comparison with the\noptimization benchmark\n-> policy need', C_STO)

    for y in (0.72, 0.545, 0.37):
        arrow(ax, (0.677, y), (0.726, y))
    arrow(ax, (0.677, 0.16), (0.726, 0.16), color=C_STO)

    # ---- legend ------------------------------------------------------------
    items = ((C_IN, 'input data'), (C_PHY, 'building simulation (5RC)'),
             (C_BEH, 'household decision (TPB)'),
             (C_INS, 'tenure and cost rules'), (C_STO, 'random draw / benchmark'),
             (C_FB, 'feedback'), (C_OUT, 'results'))
    x0 = 0.02
    for c, t in items:
        patch = FancyBboxPatch((x0, -0.035), 0.014, 0.018,
                     boxstyle='square,pad=0', linewidth=1.4,
                     edgecolor=c, facecolor=FILL[c])
        patch.set_clip_on(False)
        ax.add_patch(patch)
        ax.text(x0 + 0.020, -0.026, t, fontsize=11, va='center', color=MUTED)
        x0 += 0.030 + 0.0088 * len(t)

    out = Path(__file__).parent / 'model_overview.png'
    fig.savefig(out, dpi=200, bbox_inches='tight')
    print(f'saved: {out}')


if __name__ == '__main__':
    main()
