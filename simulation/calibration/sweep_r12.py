"""Calibration round 12: re-pin ADOPTION_RATE_SCALE after the portable
fallback (structural change, active in all years -> hindcast moved).

Runs the FULL Vienna simulation once per candidate scale, scores the
dwelling adoption rate against the observed anchors (2012/20/22/24),
writes calibration_sweep_r12_results.csv, prints the winner.

Usage:  python calibration/sweep_r10.py            (from simulation/)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import simulation_zsp as sz

SCALES = [0.017, 0.018, 0.019, 0.020, 0.021, 0.023]

rows = []
for scale in SCALES:
    sz.ADOPTION_RATE_SCALE = scale
    print(f"\n=== scale {scale} ===")
    _, yearly, _, _, _, _ = sz.run_simulation(test_mode=False, seed=42)

    res = {}
    for yr, obs in sz.OBSERVED_ADOPTION.items():
        model = yearly.loc[yearly.year == yr, 'dwelling_adoption_rate'].iloc[0]
        res[yr] = 100 * (model - obs)
    rmse = float(np.sqrt(np.mean([r ** 2 for r in res.values()])))
    rate_2050 = yearly.loc[yearly.year == 2050, 'dwelling_adoption_rate'].iloc[0]
    rows.append({'scale': scale, 'rmse_pp': round(rmse, 3),
                 **{f'res_{y}_pp': round(r, 2) for y, r in res.items()},
                 'rate_2050': round(100 * rate_2050, 1)})
    print(f"scale {scale}: RMSE {rmse:.2f}pp | residuals {res} | 2050 {100*rate_2050:.1f}%")

df = pd.DataFrame(rows).sort_values('rmse_pp')
out = Path(__file__).parent / 'calibration_sweep_r12_results.csv'
df.to_csv(out, index=False)
print('\n', df.to_string(index=False))
print(f"\nWINNER: scale {df.iloc[0]['scale']} (RMSE {df.iloc[0]['rmse_pp']}pp)")
print(f"-> set ADOPTION_RATE_SCALE in simulation_zsp.py, then rerun the official run")
print(f"saved: {out}")
