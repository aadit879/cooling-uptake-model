"""Policy scenario runs on the REFERENCE configuration (ICHEC RCP4.5).

Six policy configurations, each run with SEEDS seeds, against the base:
  P1_consent   tenure barriers halfway to owner level (tenancy law reform)
  P2_subsidy   30 percent purchase subsidy for low income households
  P3_market    hazard scale ramps to 3x by 2050 (reference runs at 2x)
  P4_shading   external shading programme, 5 percent of stock per year
  P5_targeted  P1 + P2 + P4 only in heat risk class 4 and 5 tracts
  P6_combined  P1 + P2 + P4 citywide
  P7_combined_market  P6 plus market transformation (hazard to 3x by 2050)

All levers start in 2026, so every run's hindcast is bit identical to the
base. Output: output/policies/<name>/seed_<n>/sim_yearly_results.csv and
sim_zsp_results.csv. Existing seed folders are skipped (resumable).

Usage:  python run_policies.py
"""

import os
from pathlib import Path

import geopandas as gpd

import simulation_zsp as sz

OUT = Path(__file__).parent / 'output' / 'policies'
SEEDS = range(1, 6)

RISK_GPKG = (Path(__file__).parent.parent / 'Data' / 'Socio_economic data'
             / 'f94ed675e15cd06a93a069b465529b40' / 'Final_Results'
             / 'Heat_Risk_2019_Vienna_4mapping.gpkg')


def risk_belt_tracts():
    g = gpd.read_file(RISK_GPKG)[['ZGEB_ID', 'HRI_Ave_RC']]
    return set(g.loc[g.HRI_Ave_RC >= 4, 'ZGEB_ID'])



# ---------------------------------------------------------------------------
# REFERENCE CONFIGURATION (round 26, 2026-11-11): the declared post-2025
# regime on which the ensemble and the policies run. All behavioural shares
# and gamma ramp from their calibrated values in 2026 to the targets below
# by 2040; the market pace (lambda) ramps to 2x by 2050. The hindcast is
# bit identical to the calibration, lambda stays 0.018.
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

# name -> dict of module attributes to set (unlisted ones reset to default).
# The DEFAULTS now carry the reference configuration, so every policy runs
# ON TOP of the reference, not on the frozen October baseline.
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
    # the reference already runs at pace x2, so market maturation now
    # means the pace reaches 3x by 2050
    'P3_market':   {'LAMBDA_RAMP_2050': 3.0},
    'P4_shading':  {'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05},
    'P5_targeted': {'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
                    'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05,
                    'POLICY_TRACTS': 'BELT'},
    'P6_combined': {'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
                    'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05},
    # P6 plus an assumed supply side response: the package also
    # matures the installer and product market, pace reaches 3x by 2050
    'P7_combined_market': {'POLICY_CONSENT_REFORM': True,
                           'POLICY_SUBSIDY_LOW': 0.30,
                           'PASSIVE_SCENARIO': 'passive_low',
                           'RENOVATION_RATE': 0.05,
                           'LAMBDA_RAMP_2050': 3.0},
}


def main():
    belt = risk_belt_tracts()
    print(f'risk belt tracts: {len(belt)}')
    sz.CLIMATE_SCENARIO = 'RCP45'
    sz.DISCOMFORT_CLIMATE_FILTER = None

    for name, cfg in POLICIES.items():
        for key, val in DEFAULTS.items():
            setattr(sz, key, val)
        for key, val in cfg.items():
            setattr(sz, key, belt if val == 'BELT' else val)
        sz._DISCOMFORT_CURVES = None     # rebuild curves for passive on/off
        sz._SHARE_CACHE.clear()          # tech share cache keyed per subsidy

        for seed in SEEDS:
            out = OUT / name / f'seed_{seed}'
            if (out / 'sim_zsp_results.csv').exists():
                print(f'{name} seed {seed}: done, skipping')
                continue
            os.makedirs(out, exist_ok=True)
            print(f'\n========== {name} seed {seed} ==========')
            df_zsp, df_yearly, df_tech, cohorts, gdf, df_arch = \
                sz.run_simulation(test_mode=False, seed=seed)
            df_yearly.to_csv(out / 'sim_yearly_results.csv', index=False)
            df_zsp.to_csv(out / 'sim_zsp_results.csv', index=False)
            df_tech.to_csv(out / 'sim_tech_results.csv', index=False)

    print('\nAll policy runs done:', OUT)


if __name__ == '__main__':
    main()
