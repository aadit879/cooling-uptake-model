"""Parameter x market-pace scenario grid, post-2025 ramp design (round 26).

Every parameter change starts in 2026 and ramps linearly to its target by
2040, then holds. The hindcast is therefore byte-identical in every run,
lambda stays at its calibrated 0.018, and NO refits are needed. RMSE is
still printed per row as a built-in check: it must be ~0.89pp everywhere.

  block A   baseline, lambda ramp x1 / x2 / x3 / x4                    4
  block B   each parameter ramped to x2, at lambda x1 / x2 / x3       15
  block C   gamma ramped to x3 (1.2), at lambda x2 / x3                2
  block D   ALL parameters ramped to x2, at lambda x2 / x3             2
  block E   ALL parameters ramped to x3, at lambda x2 / x3             2
                                                                      25

Parameters and their ramp targets (reached by 2040):
  gamma      0.4  -> x2 0.8            -> x3 1.2
  theta      halfway to 1.0 (x2)       -> 75% of the way (x3)
  phi        0.5  -> 0.75              -> 0.875
  income     halfway to 1.0            -> 75% of the way
  ownership  halfway to 1.0            -> 75% of the way

Lambda ramps 2026-2050 (the market matures over the whole period, the
behavioural/policy shifts complete by 2040).

25 combinations x 2 climates = 50 runs, ~75 minutes. Seed 42.

Outputs, all written continuously:
  scenario_grid_results.csv        one row per combination
  scenario_grid_yearly_series.csv  yearly adoption path per run (fan plot)

Usage:  python sweep_scenarios.py              (all 25)
        python sweep_scenarios.py A B          (selected blocks)
"""
import contextlib
import io
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import adoption_model as sz

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results' / 'behavioural_range_summary.csv'
SERIES_OUT = ROOT / 'results' / 'behavioural_range.csv'
_series = []

BASE_RMSE = 0.89          # calibrated hindcast; every row must reproduce it


def _towards(base, frac):
    """A dict moved `frac` of the way from its values to 1.0."""
    return {k: v + frac * (1.0 - v) for k, v in base.items()}


# ramp targets per parameter and variant (the value reached by 2040)
TARGETS = {
    'gamma':     {'x2': 0.8, 'x3': 1.2},
    'theta':     {'x2': _towards(sz.DECISION_CEILING, 0.5),
                  'x3': _towards(sz.DECISION_CEILING, 0.75)},
    'phi':       {'x2': 0.75, 'x3': 0.875},
    'income':    {'x2': _towards(sz.INCOME_SCORES, 0.5),
                  'x3': _towards(sz.INCOME_SCORES, 0.75)},
    'ownership': {'x2': _towards(sz.OWNERSHIP_EFFECTS, 0.5),
                  'x3': _towards(sz.OWNERSHIP_EFFECTS, 0.75)},
}
ATTR = {'gamma': 'GAMMA_TARGET', 'theta': 'THETA_TARGET',
        'phi': 'PHI_TARGET', 'income': 'INCOME_TARGET',
        'ownership': 'OWNERSHIP_TARGET'}
PARAMS = list(TARGETS)

TOTAL_RUNS = 50
_done = [0]
_t0 = time.time()


def _progress():
    _done[0] += 1
    d = min(_done[0], TOTAL_RUNS)
    bar = '#' * int(30 * d / TOTAL_RUNS) + '-' * (30 - int(30 * d / TOTAL_RUNS))
    eta = ''
    if d >= 2:
        left = (TOTAL_RUNS - d) * (time.time() - _t0) / d
        eta = f' | ~{left/60:.0f} min left'
    print(f'  [{bar}] {100 * d // TOTAL_RUNS}%  run {d}/{TOTAL_RUNS}{eta}')


def clear_all():
    sz.POLICY_CONSENT_REFORM = False
    sz.POLICY_SUBSIDY_LOW = 0.0
    sz.POLICY_TRACTS = None
    sz.PASSIVE_SCENARIO = 'none'
    sz.ADOPTION_RATE_SCALE = 0.018
    sz.GAMMA_TARGET = None
    sz.THETA_TARGET = None
    sz.PHI_TARGET = None
    sz.INCOME_TARGET = None
    sz.OWNERSHIP_TARGET = None
    sz._DISCOMFORT_CURVES = None


def apply_targets(names, variant):
    for n in names:
        setattr(sz, ATTR[n], TARGETS[n][variant])


def run_one(scen, ramp):
    sz.CLIMATE_SCENARIO = scen
    sz.LAMBDA_RAMP_2050 = None if ramp == 1 else float(ramp)
    sz._DISCOMFORT_CURVES = None
    _, yearly, _, _, _, _ = sz.run_simulation(test_mode=False, seed=SEED)
    run_one.last_yearly = yearly[['year', 'dwelling_adoption_rate']].copy()
    res = {y: 100 * (yearly.loc[yearly.year == y,
                                'dwelling_adoption_rate'].iloc[0] - o)
           for y, o in sz.OBSERVED_ADOPTION.items()}
    rmse = (sum(v * v for v in res.values()) / len(res)) ** 0.5
    g = lambda yr: 100 * yearly.loc[yearly.year == yr,
                                    'dwelling_adoption_rate'].iloc[0]
    _progress()
    return rmse, g(2035), g(2050), res


def _keep_series(label, ramp, climate):
    for _, yr in run_one.last_yearly.iterrows():
        _series.append({'scenario': label, 'lambda_ramp': ramp,
                        'climate': climate, 'year': int(yr['year']),
                        'rate_pct': round(100 * yr['dwelling_adoption_rate'], 2)})
    SERIES_OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(_series).to_csv(SERIES_OUT, index=False)


def both(block, label, ramp, rows):
    print(f'\n\n######## [{block}] {label} | lambda x{ramp} ########')
    rmse, r35, r45, res = run_one('RCP45', ramp)
    _keep_series(label, ramp, 'RCP45')
    _, _, r85, _ = run_one('RCP85', ramp)
    _keep_series(label, ramp, 'RCP85')
    row = {'block': block, 'scenario': label, 'lambda_ramp': ramp,
           'rmse_pp': round(rmse, 2),
           'rate_2035_rcp45': round(r35, 1),
           'rate_2050_rcp45': round(r45, 1),
           'rate_2050_rcp85': round(r85, 1),
           'climate_delta_pp': round(r85 - r45, 2)}
    row.update({f'res_{y}_pp': round(v, 2) for y, v in res.items()})
    rows.append(row)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    flag = '' if abs(rmse - BASE_RMSE) < 0.02 else '   <-- HINDCAST MOVED, BUG'
    print(f'\n  -> RMSE {rmse:.2f}pp | 2050 {r45:.1f}% / {r85:.1f}% | '
          f'delta {r85 - r45:+.2f}pp{flag}')


blocks = [b.upper() for b in sys.argv[1:]] or list('ABCDE')
rows = []

if 'A' in blocks:
    clear_all()
    for ramp in (1, 2, 3, 4):
        both('A', 'baseline', ramp, rows)

if 'B' in blocks:
    for name in PARAMS:
        clear_all()
        apply_targets([name], 'x2')
        for ramp in (1, 2, 3):
            both('B', f'{name} x2', ramp, rows)

if 'C' in blocks:
    clear_all()
    apply_targets(['gamma'], 'x3')
    for ramp in (2, 3):
        both('C', 'gamma x3', ramp, rows)

for block, variant in (('D', 'x2'), ('E', 'x3')):
    if block not in blocks:
        continue
    clear_all()
    apply_targets(PARAMS, variant)
    for ramp in (2, 3):
        both(block, f'all {variant}', ramp, rows)

clear_all()
sz.LAMBDA_RAMP_2050 = None

df = pd.DataFrame(rows)
print('\n\n========== post-2025 ramp grid, seed 42 ==========')
print(df[['block', 'scenario', 'lambda_ramp', 'rmse_pp',
          'rate_2050_rcp45', 'rate_2050_rcp85',
          'climate_delta_pp']].to_string(index=False))
print(f'\nwritten: {OUT}')
print('\nCheck: rmse_pp must be ~0.89 in every row. Anything else means a')
print('ramp leaked into the hindcast.')
