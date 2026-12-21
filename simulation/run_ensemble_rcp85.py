"""Seed ensemble of the REFERENCE configuration under MOHC RCP8.5.

Identical to run_ensemble.py in every setting except CLIMATE_SCENARIO,
so the two ensembles differ only in the hot-day trajectory (53 d in 2050
and 86 d in 2080, against 38 and 43 under RCP4.5).

Writes only to output/ensemble_rcp85/ and touches nothing in
simulation_zsp.py or in the existing RCP4.5 results. Seeds are fixed, so
every rerun reproduces identical results, and completed seeds are
skipped, so the script can be stopped and resumed.

Usage:  python run_ensemble_rcp85.py            (seeds 1..15)
        python run_ensemble_rcp85.py 1 5        (seeds 1..5)
"""

import os
import sys
from pathlib import Path

import simulation_zsp as sz

OUT = Path(__file__).parent / 'output' / 'ensemble_rcp85'


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 2 else 1
    last = int(sys.argv[2]) if len(sys.argv) > 2 else 15

    sz.CLIMATE_SCENARIO = 'RCP85'
    sz.DISCOMFORT_CLIMATE_FILTER = None
    sz.PASSIVE_SCENARIO = 'none'
    # REFERENCE configuration, identical to run_ensemble.py
    sz.GAMMA_TARGET = 0.8
    sz.THETA_TARGET = {'owner': 0.85, 'private_renter': 0.65,
                       'social_housing': 0.75}
    sz.PHI_TARGET = 0.75
    sz.INCOME_TARGET = {'low': 0.65, 'mid': 0.8, 'high': 0.95}
    sz.OWNERSHIP_TARGET = {'owner': 1.0, 'private_renter': 0.675,
                           'social_housing': 0.8}
    sz.LAMBDA_RAMP_2050 = 2.0
    sz._DISCOMFORT_CURVES = None

    for seed in range(first, last + 1):
        out = OUT / f'seed_{seed}'
        if (out / 'sim_zsp_results.csv').exists():
            print(f'seed {seed}: already done, skipping')
            continue
        os.makedirs(out, exist_ok=True)
        print(f'\n================ seed {seed} -> {out} ================')
        df_zsp, df_yearly, df_tech, cohorts, gdf, df_arch = sz.run_simulation(
            test_mode=False, seed=seed)
        df_yearly.to_csv(out / 'sim_yearly_results.csv', index=False)
        df_zsp.to_csv(out / 'sim_zsp_results.csv', index=False)
        df_tech.to_csv(out / 'sim_tech_results.csv', index=False)
        print(f'seed {seed} saved')

    print('\nEnsemble done:', OUT)


if __name__ == '__main__':
    main()
