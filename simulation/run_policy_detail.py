"""One full-detail run per policy (seed 42) on the REFERENCE configuration.

Same six policies as run_policies.py, but saving ALL output files including
sim_tech_results.csv (technology by income and tenure), which the 5-seed
policy runs do not write. For composition figures; the 5-seed runs stay the
source for adoption/kh numbers.

Output: output/policy_detail/<name>/   ~15 minutes total.
Usage:  python run_policy_detail.py        (from simulation/)
"""
import sys
from pathlib import Path

import geopandas as gpd

sys.path.insert(0, str(Path(__file__).parent))
import simulation_zsp as sz

OUT = Path(__file__).parent / 'output' / 'policy_detail'

RISK_GPKG = (Path(__file__).parent.parent / 'Data' / 'Socio_economic data'
             / 'f94ed675e15cd06a93a069b465529b40' / 'Final_Results'
             / 'Heat_Risk_2019_Vienna_4mapping.gpkg')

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
DEFAULTS = {
    'POLICY_CONSENT_REFORM': False,
    'POLICY_SUBSIDY_LOW': 0.0,
    'POLICY_TRACTS': None,
    'PASSIVE_SCENARIO': 'none',
    'RENOVATION_RATE': 0.015,
    **REFERENCE,
}
POLICIES = {
    'P1_consent':  {'POLICY_CONSENT_REFORM': True},
    'P2_subsidy':  {'POLICY_SUBSIDY_LOW': 0.30},
    'P3_market':   {'LAMBDA_RAMP_2050': 3.0},
    'P4_shading':  {'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05},
    'P5_targeted': {'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
                    'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05,
                    'POLICY_TRACTS': 'BELT'},
    'P6_combined': {'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
                    'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05},
    'P7_combined_market': {'POLICY_CONSENT_REFORM': True,
                           'POLICY_SUBSIDY_LOW': 0.30,
                           'PASSIVE_SCENARIO': 'passive_low',
                           'RENOVATION_RATE': 0.05,
                           'LAMBDA_RAMP_2050': 3.0},
}


def risk_belt_tracts():
    g = gpd.read_file(RISK_GPKG)[['ZGEB_ID', 'HRI_Ave_RC']]
    return set(g.loc[g.HRI_Ave_RC >= 4, 'ZGEB_ID'])


belt = None
for name, overrides in POLICIES.items():
    cfg = {**DEFAULTS, **overrides}
    if cfg.get('POLICY_TRACTS') == 'BELT':
        if belt is None:
            belt = risk_belt_tracts()
        cfg['POLICY_TRACTS'] = belt
    for k, v in cfg.items():
        setattr(sz, k, v)
    sz.CLIMATE_SCENARIO = 'RCP45'
    sz.ADOPTION_RATE_SCALE = 0.018
    sz._DISCOMFORT_CURVES = None

    out = OUT / name
    if (out / 'sim_tech_results.csv').exists():
        print(f'{name}: already done, skipping')
        continue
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
    print(f'  -> {name}: 2050 {r50:.1f}%')

for k, v in DEFAULTS.items():
    setattr(sz, k, v if k not in ('POLICY_TRACTS',) else None)
print('\ndone - six policy detail runs saved to output/policy_detail/.')
