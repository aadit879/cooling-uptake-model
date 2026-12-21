"""Seed ensemble of the REFERENCE configuration (ICHEC RCP4.5).

Purpose: tract level maps from a single seed are dominated by draw noise
in small cohorts. Averaging n seeds cuts the noise by sqrt(n); with 15
seeds a typical tract's +-5 pp seed spread drops to ~1.3 pp, below the
colour resolution of a map. Citywide results are unaffected (+-0.25 pp).

Touches NOTHING in simulation_zsp.py and writes only to output/ensemble/.
Seeds are fixed, so every rerun reproduces identical results. Already
completed seeds are skipped, so the script can be stopped and resumed.

Usage:  python run_ensemble.py            (seeds 1..15)
        python run_ensemble.py 1 10      (seeds 1..10)
"""

import os
import sys
from pathlib import Path

import simulation_zsp as sz

OUT = Path(__file__).parent / 'output' / 'ensemble'


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 2 else 1
    last = int(sys.argv[2]) if len(sys.argv) > 2 else 15

    sz.CLIMATE_SCENARIO = 'RCP45'
    sz.DISCOMFORT_CLIMATE_FILTER = None
    sz.PASSIVE_SCENARIO = 'none'
    # REFERENCE configuration (round 26): post-2025 ramps to the declared
    # targets by 2040, market pace to 2x by 2050. Hindcast bit identical
    # to the calibration, lambda stays 0.018.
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
        print(f'seed {seed} saved')

    print('\nEnsemble done:', OUT)


if __name__ == '__main__':
    main()
