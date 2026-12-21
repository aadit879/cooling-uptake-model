"""Run the full production matrix in one go.

    conda activate py313_base_geo
    python run_production.py

18 runs in three blocks (Vienna building stock, ~30 min):

  A. Main results      10  2 climates x 5 passive scenarios, no target, organic market
                           -> adoption, costs, the passive effect
  C. Equity target      4  comfort floor 1200 Kh from 2040, 2 climates x
                           {no passive, passive high + Renovation Wave}
                           -> what the target costs, and whether renovation makes it cheaper
  D. Market capacity    4  floor 1200, MOHC RCP8.5, {none, high+RenoWave} x
                           delivery capacity {x2, unlimited}
                           -> how much faster the market must deliver to meet the target
                           (the organic-market point is block C's MOHC runs)

Climates: ICHEC RCP4.5 (moderate) and MOHC RCP8.5 (extreme). ICHEC RCP8.5 sits
between them and added nothing (adoption within ~2 points), so it is dropped.

Results: output/<today>_production/<scenario>/ (one subfolder per run).
Completed runs are skipped, so the script can be re-run after an interruption.
Stray COMFORT_FLOOR / DIFFUSION_* environment variables are ignored: every run
sets its own, so a leftover shell variable cannot contaminate the batch.
"""

import os
import subprocess
import sys
from datetime import date

# Region switch: 'vienna' or 'austria'. Just edit this line and run.
#   vienna  -> 5RC output_vienna  + Vienna building stock (MA20)
#   austria -> 5RC output_austria + Austrian stock (Invert counts)
# Results go to output/<date>_production[_austria]/.
REGION = 'vienna'

RUN_GROUP = (f'{date.today().isoformat()}_production'
             + ('' if REGION == 'vienna' else f'_{REGION}'))
CLIMATES = ['ICHEC_RCP45', 'MOHC_RCP85']
HARD_CLIMATE = 'MOHC_RCP85'          # the demanding case, used for block D
COMFORT_FLOOR = '1200'                # Kh per household per year, from 2040
# 1200 ~ the comfort level households experienced in 2010 (simulation hindcast:
# ~1,250 Kh/household with <2% AC ownership) - 'restore 2010 summer comfort'

# Environment keys every run sets explicitly (so leftovers cannot leak in)
CONTROLLED = ['CLIMATE_MODEL', 'PASSIVE_SCENARIO', 'RENOVATION_RATE', 'COMFORT_FLOOR',
              'COMFORT_FLOOR_YEAR', 'DIFFUSION_SCALE', 'DIFFUSION_MIDPOINT',
              'DIFFUSION_UNLIMITED', 'PENALTY_SCALE', 'STOCK_REGION',
              'CLIMATE_REGION']

DEEP = {'PASSIVE_SCENARIO': 'high', 'RENOVATION_RATE': '0.03'}   # passive high + Renovation Wave

RUNS = []

# --- A. Main results: no target, organic market ---------------------------------
for climate in CLIMATES:
    for passive in ['none', 'low', 'high']:
        RUNS.append({'CLIMATE_MODEL': climate, 'PASSIVE_SCENARIO': passive})
    for passive in ['low', 'high']:
        RUNS.append({'CLIMATE_MODEL': climate, 'PASSIVE_SCENARIO': passive,
                     'RENOVATION_RATE': '0.03'})

# --- C. Equity target at the organic market pace --------------------------------
for climate in CLIMATES:
    RUNS.append({'CLIMATE_MODEL': climate, 'PASSIVE_SCENARIO': 'none',
                 'COMFORT_FLOOR': COMFORT_FLOOR})
    RUNS.append({'CLIMATE_MODEL': climate, **DEEP, 'COMFORT_FLOOR': COMFORT_FLOOR})

# --- D. How much market capacity the target needs (hard climate) -----------------
for scen in [{'PASSIVE_SCENARIO': 'none'}, DEEP]:
    for ramp in [{'DIFFUSION_SCALE': '2.0'}, {'DIFFUSION_UNLIMITED': '1'}]:
        RUNS.append({'CLIMATE_MODEL': HARD_CLIMATE, **scen,
                     'COMFORT_FLOOR': COMFORT_FLOOR, **ramp})


def label(env):
    lab = f"{env['CLIMATE_MODEL']}_{env['PASSIVE_SCENARIO']}"
    if env.get('RENOVATION_RATE') == '0.03':
        lab += '_ren03'
    if env.get('COMFORT_FLOOR'):
        lab += f"_floor{int(float(env['COMFORT_FLOOR']))}"
    if env.get('DIFFUSION_UNLIMITED') == '1':
        lab += '_capfree'
    elif env.get('DIFFUSION_SCALE'):
        lab += f"_ramp{env['DIFFUSION_SCALE']}"
    return lab


def make_comparison_figure(batch_dir):
    """Adoption comparison across all scenarios: 3 climate panels x 5 lines + observed."""
    import pandas as pd
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    INK, SEC, MUT, GRID, SURF = '#0b0b0b', '#52514e', '#898781', '#e1e0d9', '#fcfcfb'
    plt.rcParams.update({'font.family': 'Segoe UI', 'text.color': INK,
                         'axes.edgecolor': '#c3c2b7', 'axes.labelcolor': SEC,
                         'xtick.color': MUT, 'ytick.color': MUT,
                         'axes.facecolor': SURF, 'figure.facecolor': SURF})

    series = [('none', 'No passive', '#2a78d6', '-'),
              ('low', 'Passive low (1.5%/yr reno)', '#1baf7a', '-'),
              ('high', 'Passive high (1.5%/yr reno)', '#eb6834', '-'),
              ('low_ren03', 'Passive low (3%/yr reno)', '#1baf7a', (0, (4, 2))),
              ('high_ren03', 'Passive high (3%/yr reno)', '#eb6834', (0, (4, 2)))]

    def traj(path):
        s = pd.read_csv(os.path.join(path, 'adoption_summary.csv'))
        res = s[s['building_category'].str.strip().str.startswith(('SFH', 'MFH'))]
        w = res['total_stock']
        years = sorted(int(c) for c in s.columns if c.isdigit())
        return years, [float((res[str(y)] * w).sum() / w.sum()) for y in years]

    fig, axes = plt.subplots(1, len(CLIMATES), figsize=(4.6 * len(CLIMATES), 5),
                             sharey=True, squeeze=False)
    axes = axes[0]
    for ax, climate in zip(axes, CLIMATES):
        ax.grid(True, color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for sp in ['top', 'right']:
            ax.spines[sp].set_visible(False)
        for run, lab, col, ls in series:
            path = os.path.join(batch_dir, f'{climate}_{run}')
            if not os.path.exists(os.path.join(path, 'adoption_summary.csv')):
                continue
            years, vals = traj(path)
            ax.plot(years, vals, color=col, ls=ls, lw=2.0,
                    label=lab if ax is axes[0] else None)
        ax.plot([2012, 2020, 2022, 2024], [1.8, 5.3, 7.8, 10.0], 'o', color=INK, ms=6,
                label='Observed (Mikrozensus)' if ax is axes[0] else None)
        ax.set_title(climate.replace('_', ' '), fontsize=11, color=INK)
        ax.set_xlabel('Year')
    axes[0].set_ylabel('Residential buildings with cooling (%)')
    axes[0].legend(frameon=False, fontsize=8.5, loc='upper left')
    fig.suptitle(f'Cost-optimal cooling adoption across climate and passive scenarios ({RUN_GROUP})',
                 fontsize=11.5)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(batch_dir, 'adoption_comparison.png')
    fig.savefig(out, dpi=150)
    print(f'Comparison figure: {out}')


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    for i, run_env in enumerate(RUNS, 1):
        lab = label(run_env)
        done_marker = os.path.join(here, 'output', RUN_GROUP, lab, 'adoption_summary.csv')
        if os.path.exists(done_marker):
            print(f'[{i:>2}/{len(RUNS)}] {lab}: already done, skipping')
            continue
        print(f'[{i:>2}/{len(RUNS)}] {lab}: running ...', flush=True)
        env = dict(os.environ)
        for key in CONTROLLED:          # drop leftovers from the calling shell
            env.pop(key, None)
        env.update(run_env)
        env['RUN_GROUP'] = RUN_GROUP
        env['STOCK_REGION'] = REGION      # building counts
        env['CLIMATE_REGION'] = REGION    # which 5RC output_<region> to read
        result = subprocess.run([sys.executable, 'run_with_learning.py'],
                                cwd=here, env=env, capture_output=True, text=True)
        if result.returncode != 0:
            print(f'    FAILED:\n{result.stderr[-800:]}')
        else:
            print(f'    done -> output/{RUN_GROUP}/{lab}/')
    print(f'\nAll runs finished. Results in output/{RUN_GROUP}/')
    make_comparison_figure(os.path.join(here, 'output', RUN_GROUP))

    # Full figure set -> output/<RUN_GROUP>/plots/
    batch = os.path.join('output', RUN_GROUP)
    for script in ['plot_indicators.py',            # headline indicators (paper/presentation)
                   'plot_heat_reduction.py',       # no cooling vs cooling vs renovation
                   'plot_adoption_trajectories.py', 'plot_passive_effect.py',
                   'plot_electricity_demand.py', 'plot_technology_mix.py',
                   'plot_discomfort.py', 'plot_adoption_by_segment.py']:
        r = subprocess.run([sys.executable, os.path.join('plots', script), batch],
                           cwd=here, capture_output=True, text=True)
        print(r.stdout.strip() if r.returncode == 0 else f'{script} FAILED:\n{r.stderr[-400:]}')


if __name__ == '__main__':
    main()
