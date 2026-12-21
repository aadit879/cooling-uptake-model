"""Calibration round 23: re-pin ADOPTION_RATE_SCALE after the round 19-22 changes
(saturating form replaces min(x,1) - SN now lower in the hindcast
window, so the scale must rise to compensate).

Runs the FULL Vienna simulation once per candidate scale, scores the
dwelling adoption rate against the observed anchors (2012/20/22/24),
writes calibration_sweep_r23_results.csv, prints the winner.

Usage:  python calibration/sweep_r23.py            (from simulation/)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import simulation_zsp as sz

SCALES = [0.008, 0.010, 0.012, 0.014, 0.016, 0.018, 0.020]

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
out = Path(__file__).parent / 'calibration_sweep_r23_results.csv'
df.to_csv(out, index=False)
print('\n', df.to_string(index=False))
print(f"\nWINNER: scale {df.iloc[0]['scale']} (RMSE {df.iloc[0]['rmse_pp']}pp)")
print(f"-> set ADOPTION_RATE_SCALE in simulation_zsp.py, then rerun the official run")
print(f"saved: {out}")
