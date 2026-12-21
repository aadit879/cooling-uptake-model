"""Effect of passive renovation on system cost and energy - three variants.

    python plots/plot_passive_effect.py [batch_dir]

Writes into <batch>/plots/:
  passive_cost_stacked.png     stacked cost bars per scenario (+ % vs no passive)
  passive_savings_bars.png     savings by cost component, horizontal  -> presentation candidate
  passive_savings_climates.png savings across the three climate models -> robustness
"""

import os
import sys

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_style import (newest_batch, available_climates, apply_style, clean, cost_totals, out_dir, INK, SEC,
                        C_INV, C_MNT, C_ELE, C_PEN, C_HIGH, C_LOW, CLIMATE_LABEL)

COMPONENTS = [('investment_eur', 'Equipment', C_INV),
              ('maintenance_eur', 'Maintenance', C_MNT),
              ('electricity_eur', 'Electricity', C_ELE),
              ('discomfort_penalty_eur', 'Remaining discomfort', C_PEN)]
CLIMATES = ['ICHEC_RCP45', 'ICHEC_RCP85', 'MOHC_RCP85']   # overridden per batch in main()


def cost_stacked(batch, out, climate='ICHEC_RCP45'):
    scens = [('none', 'No passive'), ('low', 'Passive low'), ('high', 'Passive high'),
             ('high_ren03', 'Passive high\n+ Renovation Wave')]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    clean(ax)
    x = np.arange(len(scens))
    bottoms = np.zeros(len(scens))
    for key, lab, col in COMPONENTS:
        vals = np.array([cost_totals(os.path.join(batch, f'{climate}_{s}'))[key] / 1e9 for s, _ in scens])
        ax.bar(x, vals, 0.6, bottom=bottoms, color=col, label=lab)
        bottoms += vals
    for xi, tot in zip(x, bottoms):
        ax.text(xi, tot + 1.2, f'{tot:.0f}', ha='center', fontsize=11, color=INK, fontweight='bold')
        if xi > 0:
            ax.text(xi, tot + 5, f'{100 * (tot / bottoms[0] - 1):+.0f}%', ha='center',
                    fontsize=10.5, color=C_HIGH)
    ax.set_xticks(x)
    ax.set_xticklabels([l for _, l in scens], fontsize=10.5)
    ax.set_ylabel('Discounted system cost 2025-2080 (billion EUR)')
    ax.legend(frameon=False, fontsize=10, loc='upper right')
    ax.set_title(f'Cost of cooling Vienna, {CLIMATE_LABEL[climate]}', fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'passive_cost_stacked.png'), dpi=200)
    plt.close(fig)
    print('  passive_cost_stacked.png')


def savings_bars(batch, out, climate='ICHEC_RCP45', scen='high_ren03'):
    base = cost_totals(os.path.join(batch, f'{climate}_none'))
    hi = cost_totals(os.path.join(batch, f'{climate}_{scen}'))
    labs = [lab for _, lab, _ in COMPONENTS] + ['TOTAL SYSTEM COST']
    vals = [100 * (1 - hi[key] / base[key]) for key, _, _ in COMPONENTS]
    vals.append(100 * (1 - hi['total_eur'] / base['total_eur']))
    cols = [c for _, _, c in COMPONENTS] + [INK]
    fig, ax = plt.subplots(figsize=(9, 5))
    clean(ax, axis='x')
    ypos = np.arange(len(labs))[::-1]
    ax.barh(ypos, vals, 0.6, color=cols)
    for yp, v in zip(ypos, vals):
        ax.text(v + 0.5, yp, f'-{v:.0f}%', va='center', fontsize=11.5, color=INK, fontweight='bold')
    ax.set_yticks(ypos)
    ax.set_yticklabels(labs, fontsize=11)
    ax.set_xlabel('Saving versus no passive measures (%)')
    ax.set_xlim(0, max(vals) * 1.18)
    abs_saving = (base['total_eur'] - hi['total_eur']) / 1e9
    ax.set_title('What deep passive renovation saves\n'
                 f'{CLIMATE_LABEL[climate]}, Renovation-Wave pace - {abs_saving:.0f} billion EUR in total',
                 fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'passive_savings_bars.png'), dpi=200)
    plt.close(fig)
    print('  passive_savings_bars.png')


def savings_climates(batch, out, scen='high_ren03'):
    fig, ax = plt.subplots(figsize=(9.5, 5))
    clean(ax)
    x = np.arange(len(CLIMATES))
    w = 0.27
    series = [('electricity_eur', 'Electricity', C_ELE),
              ('investment_eur', 'Equipment', C_INV),
              ('total_eur', 'Total system cost', INK)]
    for i, (key, lab, col) in enumerate(series):
        vals = []
        for c in CLIMATES:
            b = cost_totals(os.path.join(batch, f'{c}_none'))
            h = cost_totals(os.path.join(batch, f'{c}_{scen}'))
            vals.append(100 * (1 - h[key] / b[key]))
        pos = x + (i - 1) * w
        ax.bar(pos, vals, w, color=col, label=lab)
        for p, v in zip(pos, vals):
            ax.text(p, v + 0.5, f'{v:.0f}', ha='center', fontsize=9.5, color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels([CLIMATE_LABEL[c] for c in CLIMATES], fontsize=10)
    ax.set_ylabel('Saving from passive renovation (%)')
    ax.legend(frameon=False, fontsize=10)
    ax.set_title('Passive savings hold across climate scenarios', fontsize=13, color=INK, loc='left')
    fig.tight_layout()
    fig.savefig(os.path.join(out, 'passive_savings_climates.png'), dpi=200)
    plt.close(fig)
    print('  passive_savings_climates.png')


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else newest_batch()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(here)
    apply_style()
    global CLIMATES
    CLIMATES = available_climates(batch)
    out = out_dir(batch)
    print(f'writing to {out}/')
    cost_stacked(batch, out)
    savings_bars(batch, out)
    savings_climates(batch, out)


if __name__ == '__main__':
    main()
