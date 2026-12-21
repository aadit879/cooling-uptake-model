"""Calibration round 13: re-pin ADOPTION_RATE_SCALE after the two
2026-10-13 fixes (review findings 1 and 2).

WHAT CHANGED SINCE ROUND 12
  1. get_hot_days rewritten. The tract value (a multi-year average) is now
     used only as a SPATIAL RATIO; the LEVEL comes from observed weather in
     the hindcast and from the 5RC weather series in the projection. Hot days
     in 2024 go from 22 to 36, and the model finally operates inside the
     5RC lookup table's range instead of extrapolating below it.
     -> the attitude heat term is no longer clipped to zero, so intention
        rises and the scale must come DOWN.
  2. TECH_LIFETIME de-shadowed. Equipment turnover is back to 10/15/20/20
     (portable / split / heat pump / central) instead of 8/15/18/10.

Both are structural and active in ALL years, so the hindcast moved and the
scale has to be re-fitted from scratch. The grid is deliberately wide and
starts well below the round-12 winner (0.023).

THREE SEEDS PER SCALE. Every previous round used seed 42 only, so it could
not distinguish a real difference from Monte Carlo noise (review finding 10
estimates sigma ~0.33 pp on the 2050 rate). This round reports the mean and
the spread, and the winner is chosen on mean RMSE.

Runtime: len(SCALES) x len(SEEDS) full Vienna runs, roughly 4 min each.
With the defaults below that is 24 runs, about 1.5 hours. Run it in the
background and come back to it.

Usage:  python calibration/sweep_r13.py          (from simulation/)
Then:   set ADOPTION_RATE_SCALE in simulation_zsp.py to the winner
        and rerun run_climate_scenarios.py for the official batch.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import simulation_zsp as sz

SCALES = [0.012, 0.014, 0.016, 0.018, 0.020, 0.023]
SEEDS = [42, 43, 44]

rows = []
for scale in SCALES:
    sz.ADOPTION_RATE_SCALE = scale
    print(f"\n{'=' * 60}\n=== scale {scale} ===\n{'=' * 60}")

    for seed in SEEDS:
        _, yearly, _, _, _, _ = sz.run_simulation(test_mode=False, seed=seed)

        res = {}
        for yr, obs in sz.OBSERVED_ADOPTION.items():
            model = yearly.loc[yearly.year == yr, 'dwelling_adoption_rate'].iloc[0]
            res[yr] = 100 * (model - obs)
        rmse = float(np.sqrt(np.mean([r ** 2 for r in res.values()])))
        rate_2050 = 100 * yearly.loc[yearly.year == 2050,
                                     'dwelling_adoption_rate'].iloc[0]

        # Shape check: the observed series accelerates 2.5x between the two
        # halves of the window (0.44 -> 1.175 pp/yr). Round 12 only managed
        # 1.18x and no value of the scale could fix it, because the heat term
        # was flat. If fix 1 worked, this ratio should now be able to move.
        def rate(y):
            return 100 * yearly.loc[yearly.year == y,
                                    'dwelling_adoption_rate'].iloc[0]
        slope_early = (rate(2020) - rate(2012)) / 8
        slope_late = (rate(2024) - rate(2020)) / 4

        rows.append({
            'scale': scale, 'seed': seed, 'rmse_pp': round(rmse, 3),
            **{f'res_{y}_pp': round(r, 2) for y, r in res.items()},
            'slope_12_20': round(slope_early, 3),
            'slope_20_24': round(slope_late, 3),
            'accel_ratio': round(slope_late / slope_early, 2) if slope_early else np.nan,
            'rate_2050': round(rate_2050, 1),
        })
        print(f"  seed {seed}: RMSE {rmse:.2f}pp | 2050 {rate_2050:.1f}% | "
              f"accel {slope_late / slope_early:.2f}x"
              if slope_early else f"  seed {seed}: RMSE {rmse:.2f}pp")

df = pd.DataFrame(rows)
out = Path(__file__).parent / 'calibration_sweep_r13_results.csv'
df.to_csv(out, index=False)

agg = (df.groupby('scale')
         .agg(rmse_mean=('rmse_pp', 'mean'), rmse_sd=('rmse_pp', 'std'),
              rate_2050_mean=('rate_2050', 'mean'),
              rate_2050_sd=('rate_2050', 'std'),
              accel_mean=('accel_ratio', 'mean'))
         .round(3).sort_values('rmse_mean'))

print('\n\nPER-RUN RESULTS')
print(df.to_string(index=False))
print('\n\nAGGREGATED OVER SEEDS (winner = lowest mean RMSE)')
print(agg.to_string())

win = agg.index[0]
print(f"\nWINNER: scale {win}  "
      f"(mean RMSE {agg.loc[win, 'rmse_mean']:.3f} pp, "
      f"2050 {agg.loc[win, 'rate_2050_mean']:.1f} +/- "
      f"{agg.loc[win, 'rate_2050_sd']:.1f} pp)")
print(f"Observed acceleration ratio is 2.5x. "
      f"This round: {agg.loc[win, 'accel_mean']:.2f}x "
      f"(round 12 managed 1.18x and could not move).")
print(f"\nseed spread on the 2050 rate is the Monte Carlo noise floor - "
      f"any scenario difference smaller than that is not a result.")
print(f"\nsaved: {out}")
print(f"-> set ADOPTION_RATE_SCALE in simulation_zsp.py, then rerun "
      f"run_climate_scenarios.py")
