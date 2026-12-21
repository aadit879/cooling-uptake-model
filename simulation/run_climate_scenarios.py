"""Run the simulation for the two working climate scenarios:
ICHEC RCP4.5 (mild end) and MOHC RCP8.5 (hot end) - the same climate
envelope the optimization model spans.

Hot days are handled INSIDE get_hot_days since 2026-10-13 (review finding
1 fix): tract value = spatial ratio only; citywide level from observed
weather (hindcast) and the 5RC weather series via SERIES_HOT_DAYS
(projection). The old per-runner anchor-scaling workaround (_F45/_F85)
is removed - it would now double-scale the projection.

Output: ONE dated folder with a subfolder per scenario:
    output/run_in/<date>/ICHEC_RCP45/   output/run_in/<date>/MOHC_RCP85/

Usage:  python run_climate_scenarios.py
Then:   python plots/13_plot_adoption_scenarios.py
"""

import os
from datetime import date
from pathlib import Path

import simulation_zsp as sz

# (label, tract slot, curve source=None -> POOLED curves for ALL scenarios
#  (same as the round-12 calibration; per-model curves caused hindcast
#  divergence between scenarios - fixed 2026-09-13), passive)
# passive: 'none' | 'passive_low' | 'passive_high' (exogenous renovation-coupled
# passive measures, 1.5%/yr of pre-2000 stock from 2025)
SCENARIOS = [
    ('ICHEC_RCP45',              'RCP45', None, 'none'),
    ('ICHEC_RCP45_passive_low',  'RCP45', None, 'passive_low'),
    ('ICHEC_RCP45_passive_high', 'RCP45', None, 'passive_high'),
    ('MOHC_RCP85',               'RCP85', None, 'none'),
    ('MOHC_RCP85_passive_low',   'RCP85', None, 'passive_low'),
    ('MOHC_RCP85_passive_high',  'RCP85', None, 'passive_high'),
]
BASE_OUT = Path(__file__).parent / 'output' / 'run_in'


def main():
    # never overwrite an existing scenario batch: <date>, <date>-run2, ...
    today = date.today().isoformat()
    run_dir = BASE_OUT / today
    n = 2
    while run_dir.exists():
        run_dir = BASE_OUT / f'{today}-run{n}'
        n += 1
    print(f'Scenario batch folder: {run_dir}')
    for label, base, curve_src, passive in SCENARIOS:
        out = run_dir / label
        os.makedirs(out / 'plots', exist_ok=True)
        print(f'\n================ {label} -> {out} ================')
        sz.CLIMATE_SCENARIO = base
        sz.DISCOMFORT_CLIMATE_FILTER = curve_src
        sz.PASSIVE_SCENARIO = passive
        sz._DISCOMFORT_CURVES = None   # rebuild curves with new filter/passive

        df_zsp, df_yearly, df_tech, cohorts, gdf, df_arch = sz.run_simulation(
            test_mode=False, seed=42)

        df_zsp.to_csv(out / 'sim_zsp_results.csv', index=False)
        df_yearly.to_csv(out / 'sim_yearly_results.csv', index=False)
        df_tech.to_csv(out / 'sim_tech_results.csv', index=False)
        df_arch.to_csv(out / 'sim_archetype_results.csv', index=False)

        result_cols = ['year', 'zsp_id', 'district_id', 'adoption_rate',
                       'dwellings_adopted', 'dwellings_total', 'unmet_kh',
                       'stock_portable_ac', 'stock_split_ac',
                       'stock_heat_pump', 'stock_central_cooling',
                       'low_income_adoption', 'renter_adoption',
                       'pct_low_income', 'hot_days']
        gdf_results = gdf[['ZGEB_ID', 'geometry']].merge(
            df_zsp[result_cols], left_on='ZGEB_ID', right_on='zsp_id')
        gdf_results.to_file(out / 'sim_results.gpkg', driver='GPKG')
        print(f'{label} saved: {out}')

    print('\nDone. Figures: python plots/13_plot_adoption_scenarios.py')


if __name__ == '__main__':
    main()
