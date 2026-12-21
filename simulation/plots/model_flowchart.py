"""Simulation model flow chart - one agent-year.

    inputs  ->  want it?  ->  buy this year?  ->  which appliance?
            ->  allowed?  ->  stock  ->  results

Usage:  python plots/model_flowchart.py      (from simulation/)
Writes: simulation/plots/model_flowchart.png
"""

from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

INK, MUTED, SURFACE = '#12100e', '#7c7a74', '#fbfaf7'
DATA, EDGE = '#eceae4', '#c9c6bd'
TPB, TECH, STOCK, OUT, LOOP = '#1f6fd0', '#e2612f', '#3f3d3a', '#1f9d63', '#b07d2b'

plt.rcParams.update({'figure.facecolor': SURFACE, 'savefig.facecolor': SURFACE,
                     'font.family': 'sans-serif', 'text.color': INK})


def box(ax, x, y, w, h, title, sub=None, face=DATA, tc=INK, sc=None,
        fs=11, fs_sub=8.4, step=None):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle='round,pad=0.004,rounding_size=0.015',
                                linewidth=0, facecolor=face))
    if step:
        ax.text(x - w / 2 + 0.014, y + h / 2 - 0.028, step, ha='left',
                va='center', fontsize=8, fontweight='bold',
                color=sc or MUTED, alpha=0.85)
    ty = y + h * 0.30 if sub else y
    ax.text(x, ty, title, ha='center', va='center', fontsize=fs,
            fontweight='bold', color=tc)
    if sub:
        ax.text(x, y - h * 0.16, sub, ha='center', va='center',
                fontsize=fs_sub, color=sc or MUTED, linespacing=1.6)


def arrow(ax, p1, p2, color=MUTED, lw=2.0, style='arc3,rad=0'):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle='-|>', mutation_scale=14,
                                 linewidth=lw, color=color, shrinkA=1,
                                 shrinkB=1, connectionstyle=style))


def main():
    fig, ax = plt.subplots(figsize=(16, 8))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')

    fig.text(0.015, 0.975, 'How the simulation decides who gets cooling',
             fontsize=19, fontweight='bold', va='top')
    fig.text(0.015, 0.925,
             'One year, one group of similar buildings. Repeated every year '
             '2010-2050, for every census tract x building type x age x '
             'income x tenure.',
             fontsize=10.5, color=MUTED, va='top')

    # ---- inputs (left column) --------------------------------------------
    ax.text(0.088, 0.845, 'W H A T   G O E S   I N', fontsize=8.5,
            fontweight='bold', color=MUTED, ha='center')
    ins = [('Who lives where', 'dwellings, age,\nincome, tenure'),
           ('How hot outside', 'hot days per tract,\nper climate scenario'),
           ('How hot indoors', '5RC overheating\nper building type'),
           ('What it costs', 'equipment prices from\nthe optimization')]
    ys = [0.735, 0.575, 0.415, 0.255]
    for (t, s), y in zip(ins, ys):
        box(ax, 0.088, y, 0.155, 0.115, t, s, fs=10, fs_sub=7.9)
        ax.plot([0.166, 0.196], [y, y], color=EDGE, lw=1.6, zorder=0)
    # bundle into one feed line
    ax.plot([0.196, 0.196], [0.255, 0.735], color=EDGE, lw=1.6, zorder=0)
    arrow(ax, (0.196, 0.495), (0.244, 0.495), color=EDGE)

    # ---- the four decision steps, one clean row --------------------------
    row_y, h = 0.495, 0.315
    box(ax, 0.345, row_y, 0.185, h, 'Do they want it?',
        'heat                     25%\n'
        'neighbours               55%\n'
        'afford / allowed         20%\n'
        '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\n'
        'intention',
        face=TPB, tc='white', sc='white', fs=12.5, fs_sub=9, step='1')

    box(ax, 0.545, row_y, 0.155, h, 'Do they buy\nthis year?',
        'intention x 0.023\n= chance this year\n\nrandom draw\nper group',
        face=TPB, tc='white', sc='white', fs=12.5, fs_sub=9, step='2')

    box(ax, 0.730, row_y, 0.155, h, 'Which appliance?',
        'portable\nsplit\nheat pump\n\nTODAY: fixed\nshares by income',
        face=TECH, tc='white', sc='white', fs=12.5, fs_sub=9, step='3')

    box(ax, 0.915, row_y, 0.150, h, 'Allowed to\ninstall it?',
        'renters often\ncannot fit a\nfixed unit\n\n\u2192 portable\n   instead',
        face=TECH, tc='white', sc='white', fs=12.5, fs_sub=9, step='4')

    for x1, x2 in ((0.438, 0.468), (0.623, 0.653), (0.808, 0.840)):
        arrow(ax, (x1, row_y), (x2, row_y), color=MUTED)

    # ---- stock + results (below the row) ---------------------------------
    box(ax, 0.730, 0.155, 0.155, 0.175, 'Cooling stock',
        'add new units\nold units expire,\nget replaced',
        face=STOCK, tc='white', sc='white', fs=11.5, fs_sub=8.5)
    box(ax, 0.915, 0.155, 0.150, 0.175, 'Results',
        'who has cooling\nleftover heat (Kh)\nelectricity\nappliance mix',
        face=OUT, tc='white', sc='white', fs=11.5, fs_sub=8.5)

    arrow(ax, (0.915, 0.337), (0.772, 0.248), color=TECH, style='arc3,rad=0.16')
    arrow(ax, (0.808, 0.155), (0.840, 0.155), color=STOCK)

    # ---- feedback: today's owners are tomorrow's neighbours --------------
    arrow(ax, (0.700, 0.064), (0.345, 0.337), color=LOOP, lw=2.0,
          style='arc3,rad=-0.22')
    ax.text(0.500, 0.028, 'next year: more owners  \u2192  stronger '
            'neighbour effect  (step 1)', fontsize=9.5, color=LOOP,
            ha='center', fontweight='bold')

    # ---- background strip -------------------------------------------------
    ax.text(0.088, 0.150, 'E V E R Y   Y E A R ,   I N   T H E   '
            'B A C K G R O U N D', fontsize=8, fontweight='bold',
            color=MUTED, ha='center')
    ax.text(0.088, 0.068,
            'new buildings arrive with\ncooling pre-installed\n'
            'incomes rise\ncomfort expectations drift up\n'
            'equipment gets cheaper\nrenovation adds shading',
            fontsize=7.9, color=MUTED, ha='center', va='center',
            linespacing=1.6)

    out = Path(__file__).parent / 'model_flowchart.png'
    fig.savefig(out, dpi=200, bbox_inches='tight')
    print(f'saved: {out}')


if __name__ == '__main__':
    main()
