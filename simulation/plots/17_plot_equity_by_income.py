"""Figure 17: who gets cooling, and who endures the heat - by income group.

Counterpart of the optimization's equity_by_income.png.

Left  - adoption (% of dwellings) per income group
Right - residual discomfort (degree-hours above 26 C per household per year)
        per income group, with the 300 Kh comfort threshold marked
Solid = no passive measures, dashed = passive high.
One figure per climate scenario.

Needs a batch run AFTER the residual_kh_<seg> columns were added.

Usage:  python plots/17_plot_equity_by_income.py [batch_dir]
PNG: <batch>/fig17_equity_<CLIMATE>.png
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

SIM_DIR = Path(__file__).parent.parent

SEGCOL = {'low': '#86b6ef', 'mid': '#2a78d6', 'high': '#104281'}
CLIMATES = [('ICHEC_RCP45', 'RCP4.5 (ICHEC)'), ('MOHC_RCP85', 'RCP8.5 (MOHC)')]
COMFORT_KH = 300
INK, MUTED, GRID, SURFACE, SEC = '#0b0b0b', '#898781', '#e1e0d9', '#fcfcfb', '#c23b22'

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


def scenario_dirs(batch):
    return sorted(p for p in batch.iterdir()
                  if p.is_dir() and (p / 'sim_yearly_results.csv').exists())


def latest_batch():
    cands = []
    for p in (SIM_DIR / 'output' / 'run_in').iterdir():
        if not p.is_dir() or len(scenario_dirs(p)) < 2:
            continue
        probe = pd.read_csv(scenario_dirs(p)[0] / 'sim_yearly_results.csv', nrows=1)
        if 'residual_kh_low' in probe.columns:
            cands.append(p)
    if not cands:
        sys.exit('no batch with residual_kh_<seg> columns - rerun the scenarios first')
    return max(cands, key=lambda p: p.stat().st_mtime)


def main():
    batch = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_batch()

    for climate, clabel in CLIMATES:
        base_f = batch / climate / 'sim_yearly_results.csv'
        pass_f = batch / f'{climate}_passive_high' / 'sim_yearly_results.csv'
        if not base_f.exists():
            print(f'skip {climate} (missing)')
            continue
        runs = [(pd.read_csv(base_f), '-', 'no passive')]
        if pass_f.exists():
            runs.append((pd.read_csv(pass_f), (0, (4, 2)), 'passive high'))

        fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.4))
        for d, ls, slab in runs:
            for seg in ('high', 'mid', 'low'):
                a1.plot(d.year, d[f'adoption_rate_{seg}'] * 100,
                        color=SEGCOL[seg], linestyle=ls, linewidth=2,
                        label=f'{seg} income, {slab}')
                a2.plot(d.year, d[f'residual_kh_{seg}'],
                        color=SEGCOL[seg], linestyle=ls, linewidth=2)

        a1.set_ylabel('dwellings with cooling (%)')
        a1.set_xlabel('year')
        a1.set_ylim(bottom=0)
        a1.set_title('Who gets cooling first', loc='left', fontweight='bold')
        a1.legend(fontsize=8, loc='upper left')

        a2.axhline(COMFORT_KH, color=SEC, linewidth=1, linestyle=':')
        a2.text(2026, COMFORT_KH * 1.3, f'{COMFORT_KH} Kh comfort threshold',
                fontsize=8, color=SEC)
        a2.set_ylabel('degree-hours above 26 C\nper household per year')
        a2.set_xlabel('year')
        a2.set_ylim(bottom=0)
        a2.set_title('Who endures the heat', loc='left', fontweight='bold')

        fig.suptitle(f'The comfort gap between income groups - {clabel}',
                     fontsize=12, x=0.01, ha='left', fontweight='bold')
        fig.tight_layout(rect=[0, 0, 1, 0.94])
        (batch / 'plots').mkdir(exist_ok=True)
        path = batch / 'plots' / f'fig17_equity_{climate}.png'
        fig.savefig(path, dpi=200, bbox_inches='tight')
        plt.close(fig)
        print(f'saved: {path}')


if __name__ == '__main__':
    main()
