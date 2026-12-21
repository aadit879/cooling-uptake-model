"""Shared style for all paper figures.

One palette across line plots, boxplots and maps so the figures read as a
family. Map class colours follow the diverging blue to red scheme already
used in the heat risk maps; line figures use the same blue and red.
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# palette
BLUE = '#2166ac'      # primary line / model
RED = '#d7191c'       # accent / observed / median
ORANGE = '#fdae61'
LIGHTBLUE = '#abd9e9'
INK = '#1a1a1a'
MUTED = '#7a7f87'
SHADE = '#eef2f6'     # hindcast background

# five class map colours (risk classes 1 to 5)
CLASS5 = ['#2c7bb6', '#abd9e9', '#ffffbf', '#fdae61', '#d7191c']

plt.rcParams.update({
    'figure.facecolor': 'white',
    'savefig.facecolor': 'white',
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans'],
    'text.color': INK,
    'axes.edgecolor': INK,
    'axes.labelcolor': INK,
    'axes.titlesize': 12,
    'axes.labelsize': 10,
    'xtick.color': INK,
    'ytick.color': INK,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'axes.grid': True,
    'axes.grid.axis': 'y',
    'grid.color': MUTED,
    'grid.alpha': 0.22,
    'grid.linewidth': 0.8,
    'axes.axisbelow': True,
    'legend.frameon': False,
    'legend.fontsize': 9,
})
