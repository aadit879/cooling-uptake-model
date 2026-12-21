"""Sensitivity sweep over LOGIT_BETA, the cost sensitivity of the
technology choice.

BETA has no Austrian discrete-choice estimate, so it must be reported as a
RANGE, not a point. This runs the full Vienna simulation once per candidate
and records what actually moves: the technology mix, electricity, and
whether adoption itself is affected.

BETA = 0 reproduces the old frozen TECH_PREFERENCE shares exactly (cost is
ignored, so the 2025 anchor never moves) and is therefore the "no Option B"
control. Larger values mean households react more strongly to cost.

Writes calibration/sweep_logit_beta_results.csv.

Usage:  python calibration/sweep_logit_beta.py        (from simulation/)
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
import simulation_zsp as sz

BETAS = [0.0, 0.01, 0.02, 0.04, 0.08]
REPORT_YEARS = (2030, 2040, 2050)

rows = []
for beta in BETAS:
    sz.LOGIT_BETA = beta
    sz._ALPHA_CACHE.clear()          # alpha depends on beta
    sz._SHARE_CACHE.clear()
    print(f"\n=== LOGIT_BETA = {beta} ===")

    _, yearly, tech, _, _, _ = sz.run_simulation(test_mode=False, seed=42)

    for y in REPORT_YEARS:
        ty = tech[tech.year == y]
        units = ty.groupby('tech').dwelling_units.sum()
        tot = units.sum()
        row = {
            'beta': beta,
            'year': y,
            'adoption_pct_dwellings': round(
                100 * yearly.loc[yearly.year == y, 'dwelling_adoption_rate'].iloc[0], 2),
            'pct_portable': round(100 * units.get('portable_ac', 0) / tot, 1),
            'pct_split': round(100 * units.get('split_ac', 0) / tot, 1),
            'pct_heat_pump': round(100 * units.get('heat_pump', 0) / tot, 1),
            'pct_central': round(100 * units.get('central_cooling', 0) / tot, 1),
        }
        if 'electricity_gwh' in yearly.columns:
            row['electricity_gwh'] = round(
                yearly.loc[yearly.year == y, 'electricity_gwh'].iloc[0], 2)
        rows.append(row)
        print(f"  {y}: adoption {row['adoption_pct_dwellings']}% | "
              f"portable {row['pct_portable']}% split {row['pct_split']}% "
              f"HP {row['pct_heat_pump']}%")

df = pd.DataFrame(rows)
out = Path(__file__).parent / 'sweep_logit_beta_results.csv'
df.to_csv(out, index=False)
print('\n', df.to_string(index=False))
print(f"\nsaved: {out}")
print("Report the SPREAD across beta, not a single value.")
