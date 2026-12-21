"""Calibration round 16: re-fit the TPB weights under the new SN form.

The betas were tuned once (2026-08-19) to bend the hindcast curve, then frozen
while eleven later rounds only re-pinned lambda. The SN soft cap (round 15) is
a SHAPE change, so the betas are no longer the right ones.

Nested design, which is the only valid way to compare weightings:
  OUTER  beta grid (beta_A, beta_SN), beta_PBC fixed
  INNER  lambda sweep, pick the lambda that best matches the four anchors
Then score each weighting on three things:
  1. hindcast RMSE against 2012/2020/2022/2024
  2. 2050 dwelling adoption rate
  3. RCP8.5 minus RCP4.5 at 2050, i.e. climate sensitivity

A weighting is only interesting if it matches history AND responds to climate.

Runtime: roughly 70 full runs, about 60 to 90 minutes. Writes progress after
every beta pair, so the CSV is usable even if you stop it early.

Usage:  python calibration/sweep_betas_r16.py        (from simulation/)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import simulation_zsp as sz

SEED = 42
OUT = Path(__file__).parent / 'calibration_sweep_r16_betas.csv'

# Outer grid. beta_PBC stays at 0.20 (it carries little and is the least
# identified). Each row must sum to 1.0 with beta_PBC.
BETA_PBC = 0.20
BETA_PAIRS = [
    (0.25, 0.55),   # current, norm dominant
    (0.35, 0.45),
    (0.45, 0.35),
    (0.55, 0.25),
    (0.65, 0.15),   # attitude dominant, climate driven
]

# Inner sweep. Lower beta_SN means less self reinforcement, so lambda has to
# rise to reproduce the same observed curve.
LAMBDAS = [0.018, 0.022, 0.028, 0.036, 0.046, 0.060]


def reset():
    sz.CLIMATE_SCENARIO = 'RCP45'
    sz.POLICY_CONSENT_REFORM = False
    sz.POLICY_SUBSIDY_LOW = 0.0
    sz.LAMBDA_RAMP_2050 = None
    sz.POLICY_TRACTS = None
    sz.PASSIVE_SCENARIO = 'none'
    sz._DISCOMFORT_CURVES = None


def run_once():
    """One full run at the module's current settings. Returns (rmse, r2050)."""
    _, yearly, _, _, _, _ = sz.run_simulation(test_mode=False, seed=SEED)
    res = {}
    for yr, obs in sz.OBSERVED_ADOPTION.items():
        model = yearly.loc[yearly.year == yr, 'dwelling_adoption_rate'].iloc[0]
        res[yr] = 100 * (model - obs)
    rmse = float(np.sqrt(np.mean([r ** 2 for r in res.values()])))
    r2050 = 100 * yearly.loc[yearly.year == 2050,
                             'dwelling_adoption_rate'].iloc[0]
    return rmse, r2050, res


rows = []
for b_a, b_sn in BETA_PAIRS:
    sz.BETA_ATTITUDE = b_a
    sz.BETA_SUBJECTIVE_NORM = b_sn
    sz.BETA_PBC = BETA_PBC

    # ---- inner: find the lambda that reproduces the hindcast --------------
    best = None
    for lam in LAMBDAS:
        reset()
        sz.ADOPTION_RATE_SCALE = lam
        rmse, r2050, res = run_once()
        print(f'  A={b_a} SN={b_sn} lambda={lam}: '
              f'RMSE {rmse:.2f}pp, 2050 {r2050:.1f}%')
        if best is None or rmse < best[0]:
            best = (rmse, lam, r2050, res)

    rmse, lam, r45, res = best

    # ---- climate sensitivity at the winning lambda ------------------------
    reset()
    sz.ADOPTION_RATE_SCALE = lam
    sz.CLIMATE_SCENARIO = 'RCP85'
    sz._DISCOMFORT_CURVES = None
    _, r85, _ = run_once()

    rows.append({
        'beta_A': b_a, 'beta_SN': b_sn, 'beta_PBC': BETA_PBC,
        'best_lambda': lam,
        'rmse_pp': round(rmse, 2),
        'rate_2050_rcp45': round(r45, 1),
        'rate_2050_rcp85': round(r85, 1),
        'climate_delta_pp': round(r85 - r45, 2),
        **{f'res_{y}_pp': round(v, 2) for y, v in res.items()},
    })
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f'=== A={b_a} SN={b_sn}: lambda {lam}, RMSE {rmse:.2f}pp, '
          f'2050 {r45:.1f}%, climate delta {r85 - r45:+.2f}pp ===\n')

df = pd.DataFrame(rows)
df.to_csv(OUT, index=False)
print('\n', df.to_string(index=False))
print(f'\nwritten: {OUT}')
print('\nPick a row with RMSE <= ~1.0pp AND a climate delta clearly above the')
print('0.3-0.5pp single seed noise floor. If no row has both, no weighting of')
print('this model is climate sensitive, and that is the finding.')
