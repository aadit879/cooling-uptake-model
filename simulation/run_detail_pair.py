"""Two single detail runs for the composition comparison (R4):

  baseline   calibrated model, no post-2025 ramps, market pace x1
  reference  all ramps to x2 by 2040, market pace x2 by 2050

Each saves the FULL outputs (yearly, tract, technology-by-income) to
output/detail_<name>/. Seed 42, RCP4.5. ~5 minutes total.

Usage:  python run_detail_pair.py        (from simulation/)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import simulation_zsp as sz

OUT = Path(__file__).parent / 'output'

REFERENCE = {
    'GAMMA_TARGET': 0.8,
    'THETA_TARGET': {'owner': 0.85, 'private_renter': 0.65,
                     'social_housing': 0.75},
    'PHI_TARGET': 0.75,
    'INCOME_TARGET': {'low': 0.65, 'mid': 0.8, 'high': 0.95},
    'OWNERSHIP_TARGET': {'owner': 1.0, 'private_renter': 0.675,
                         'social_housing': 0.8},
    'LAMBDA_RAMP_2050': 2.0,
}
BASELINE = {k: None for k in REFERENCE}

for name, cfg in (('baseline', BASELINE), ('reference', REFERENCE)):
    sz.CLIMATE_SCENARIO = 'RCP45'
    sz.PASSIVE_SCENARIO = 'none'
    sz.POLICY_CONSENT_REFORM = False
    sz.POLICY_SUBSIDY_LOW = 0.0
    sz.POLICY_TRACTS = None
    sz.ADOPTION_RATE_SCALE = 0.018
    for k, v in cfg.items():
        setattr(sz, k, v)
    sz._DISCOMFORT_CURVES = None

    out = OUT / f'detail_{name}'
    out.mkdir(parents=True, exist_ok=True)
    print(f'\n================ {name} ================')
    df_zsp, df_yearly, df_tech, _, _, df_arch = sz.run_simulation(
        test_mode=False, seed=42)
    df_yearly.to_csv(out / 'sim_yearly_results.csv', index=False)
    df_zsp.to_csv(out / 'sim_zsp_results.csv', index=False)
    df_tech.to_csv(out / 'sim_tech_results.csv', index=False)
    df_arch.to_csv(out / 'sim_archetype_results.csv', index=False)
    r50 = 100 * df_yearly.loc[df_yearly.year == 2050,
                              'dwelling_adoption_rate'].iloc[0]
    print(f'  -> saved to {out.name}, 2050 {r50:.1f}%')

for k in REFERENCE:
    setattr(sz, k, None)
sz.ADOPTION_RATE_SCALE = 0.018
print('\ndone - both detail runs saved.')
