"""Single entry point for the cooling adoption models.

    python run.py adoption                  adoption under the moderate climate
    python run.py adoption --climate hot    the same under high emissions
    python run.py policies                  the seven policy scenarios
    python run.py optimum                   the least cost pathway
    python run.py range                     the spread the model can produce
    python run.py calibrate                 refit the two fitted parameters
    python run.py figures                   the figures of the paper

Every command writes to results/ and skips work that is already done, so a run
can be stopped and resumed.

The behavioural model is stochastic, so each configuration is run with several
random seeds and the results are averaged.
"""
import argparse
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'simulation'))

CLIMATE = {'moderate': 'RCP45', 'hot': 'RCP85'}

# Assumed development of the decision environment after 2025. Every behavioural
# share moves from its calibrated value in 2026 to the target below by 2040, and
# the pace at which a willing household completes a purchase doubles by 2050.
# The period up to 2025 is unaffected, so it stays identical to the calibration.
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

NO_POLICY = {
    'POLICY_CONSENT_REFORM': False,
    'POLICY_SUBSIDY_LOW': 0.0,
    'POLICY_TRACTS': None,
    'PASSIVE_SCENARIO': 'none',
    'RENOVATION_RATE': 0.015,
    **REFERENCE,
}

# Each policy changes only the entries listed. Unlisted settings fall back to
# NO_POLICY, so every scenario is measured against the same reference.
POLICIES = {
    'consent_reform': {
        'POLICY_CONSENT_REFORM': True},
    'purchase_subsidy': {
        'POLICY_SUBSIDY_LOW': 0.30},
    'market_development': {
        'LAMBDA_RAMP_2050': 3.0},
    'shading_programme': {
        'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05},
    'targeted_programme': {
        'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
        'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05,
        'POLICY_TRACTS': 'VULNERABLE'},
    'combined_programme': {
        'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
        'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05},
    'combined_with_market': {
        'POLICY_CONSENT_REFORM': True, 'POLICY_SUBSIDY_LOW': 0.30,
        'PASSIVE_SCENARIO': 'passive_low', 'RENOVATION_RATE': 0.05,
        'LAMBDA_RAMP_2050': 3.0},
}

# Tract level heat risk classes, needed only by the targeted programme and the
# spatial figures. Override with the HEAT_RISK_FILE environment variable.
HEAT_RISK_FILE = Path(os.environ.get(
    'HEAT_RISK_FILE',
    ROOT / 'Data' / 'Socio_economic data' / 'heat_risk.gpkg'))


def _model():
    import adoption_model
    return adoption_model


def _apply(model, settings):
    for key, value in settings.items():
        setattr(model, key, value)
    # the overheating curves and the technology share cache depend on the
    # settings above, so they have to be rebuilt
    model._DISCOMFORT_CURVES = None
    if hasattr(model, '_SHARE_CACHE'):
        model._SHARE_CACHE.clear()


def _run_seeds(model, out_dir, seeds, label):
    for seed in seeds:
        out = out_dir / 'seed_{}'.format(seed)
        if (out / 'tract_results.csv').exists():
            print('{} seed {}: already done'.format(label, seed))
            continue
        out.mkdir(parents=True, exist_ok=True)
        print('\n--- {}, seed {} ---'.format(label, seed))
        tract, yearly, tech = model.run_simulation(test_mode=False,
                                                   seed=seed)[:3]
        yearly.to_csv(out / 'yearly_results.csv', index=False)
        tract.to_csv(out / 'tract_results.csv', index=False)
        tech.to_csv(out / 'technology_results.csv', index=False)
        print('{} seed {}: written to {}'.format(label, seed, out))


def _mean_over_seeds(run_dir):
    """Average the per seed result files of one run into the run directory.

    The figures read the mean, the individual seeds stay where they are.
    """
    import pandas as pd
    seeds = sorted(run_dir.glob('seed_*'))
    if not seeds:
        return
    for name, keys in (('yearly_results.csv', ['year']),
                       ('tract_results.csv', ['year', 'zsp_id']),
                       ('technology_results.csv', None)):
        frames = [pd.read_csv(s / name, dtype={'zsp_id': str})
                  for s in seeds if (s / name).exists()]
        if not frames:
            continue
        df = pd.concat(frames)
        if keys is None:
            keys = [c for c in df.columns if df[c].dtype == object
                    or c == 'year']
        df = df.groupby(keys, as_index=False).mean(numeric_only=True)
        df.to_csv(run_dir / name, index=False)
    # the tract map of the final year, used by the spatial figures
    tract = run_dir / 'tract_results.csv'
    if tract.exists():
        df = pd.read_csv(tract, dtype={'zsp_id': str})
        last = df[df.year == df.year.max()].copy()
        # adoption rate per tract in percent, used by the spatial figures
        last['adoption_mean'] = (100 * last.dwellings_adopted
                                 / last.dwellings_total.clip(lower=1))
        # share of the installed units that are portable, in percent
        stock_cols = [c for c in last.columns if c.startswith('stock_')]
        if 'stock_portable_ac' in stock_cols:
            total = last[stock_cols].sum(axis=1).clip(lower=1e-9)
            last['portable_share'] = 100 * last.stock_portable_ac / total
        last.to_csv(run_dir / 'ensemble_tract_2050.csv', index=False)
    print('averaged', len(seeds), 'seeds in', run_dir)


def _policy_comparison(policies_dir):
    """One row per scenario: adoption, endured heat and the portable share."""
    import pandas as pd
    rows = {}
    for name in ['base'] + list(POLICIES):
        src = (ROOT / 'results' / 'adoption_moderate' if name == 'base'
               else policies_dir / name)
        f = src / 'yearly_results.csv'
        if not f.exists():
            continue
        d = pd.read_csv(f)
        d = d[d.year == d.year.max()].iloc[0]
        rows[name] = {
            'adopt': 100 * d.get('dwelling_adoption_rate', d.get(
                'adoption_rate', float('nan'))),
            'kh': d.get('unmet_kh_total', float('nan')),
            'electricity_gwh': d.get('electricity_gwh', float('nan')),
        }
    if rows:
        out = policies_dir / 'policy_comparison_2050.csv'
        pd.DataFrame(rows).T.to_csv(out)
        print('wrote', out)


def vulnerable_tracts():
    """Tracts in the two highest heat risk classes."""
    if not HEAT_RISK_FILE.exists():
        raise SystemExit(
            'Heat risk file not found at {}.\n'
            'Run tools/make_synthetic_inputs.py, or point HEAT_RISK_FILE at '
            'your own file with the columns described in '
            'docs/INPUT_SCHEMA.md.'.format(HEAT_RISK_FILE))
    import geopandas as gpd
    g = gpd.read_file(HEAT_RISK_FILE)[['ZGEB_ID', 'HRI_Ave_RC']]
    return set(g.loc[g.HRI_Ave_RC >= 4, 'ZGEB_ID'])


def cmd_adoption(args):
    model = _model()
    settings = dict(NO_POLICY)
    settings['CLIMATE_SCENARIO'] = CLIMATE[args.climate]
    settings['DISCOMFORT_CLIMATE_FILTER'] = None
    _apply(model, settings)
    out = ROOT / 'results' / ('adoption_' + args.climate)
    _run_seeds(model, out, range(1, args.seeds + 1),
               'adoption ' + args.climate)
    _mean_over_seeds(out)
    print('\nDone:', out)


def cmd_policies(args):
    model = _model()
    vulnerable = vulnerable_tracts()
    print('{} tracts in heat risk class 4 or 5'.format(len(vulnerable)))
    for name, changes in POLICIES.items():
        settings = dict(NO_POLICY)
        for key, value in changes.items():
            settings[key] = vulnerable if value == 'VULNERABLE' else value
        settings['CLIMATE_SCENARIO'] = CLIMATE[args.climate]
        settings['DISCOMFORT_CLIMATE_FILTER'] = None
        _apply(model, settings)
        run_dir = ROOT / 'results' / 'policies' / name
        _run_seeds(model, run_dir, range(1, args.seeds + 1), name)
        _mean_over_seeds(run_dir)
    _policy_comparison(ROOT / 'results' / 'policies')
    print('\nDone:', ROOT / 'results' / 'policies')


# Climate model behind each climate label on the optimization side
OPTIMUM_CLIMATE = {'moderate': 'ICHEC_RCP45', 'hot': 'MOHC_RCP85'}


def cmd_optimum(args):
    """The least cost pathway, with endogenous learning."""
    climate = OPTIMUM_CLIMATE[args.climate]
    out = ROOT / 'results' / 'optimum'
    out.mkdir(parents=True, exist_ok=True)
    os.environ['CLIMATE_MODEL'] = climate
    os.environ['PASSIVE_SCENARIO'] = args.passive
    os.environ['OPTIMUM_OUTPUT_ROOT'] = str(out)
    os.environ['OPTIMUM_OUTPUT_DIR'] = str(out / (climate + '_' + args.passive))
    print('writing to', out / (climate + '_' + args.passive))
    # the optimization imports its own packages by bare name
    sys.path.insert(0, str(ROOT / 'optimization'))
    sys.argv = ['run_with_learning.py']
    runpy.run_path(str(ROOT / 'optimization' / 'run_with_learning.py'),
                   run_name='__main__')


def cmd_range(args):
    """The spread the model can produce, 25 settings under two climates.

    Fifty runs in total, so this takes well over an hour. Pass --blocks to run
    only part of the grid.
    """
    sys.argv = ['behavioural_range.py'] + list(args.blocks or [])
    runpy.run_path(str(ROOT / 'simulation' / 'behavioural_range.py'),
                   run_name='__main__')


def cmd_calibrate(args):
    runpy.run_path(str(ROOT / 'simulation' / 'calibration'
                       / 'fit_adoption_rate.py'), run_name='__main__')


FIGURES = ['fig_adoption_gap', 'fig_technology_mix',
           'fig_technology_transition', 'fig_endured_heat',
           'fig_spatial_bars', 'fig_spatial_maps', 'fig_policy_plane',
           'fig_policy_deltas', 'fig_policy_maps']


def cmd_figures(args):
    (ROOT / 'figures').mkdir(exist_ok=True)
    for name in FIGURES:
        path = ROOT / 'simulation' / 'plots' / (name + '.py')
        if not path.exists():
            continue
        print('--- {} ---'.format(name))
        try:
            runpy.run_path(str(path), run_name='__main__')
        except Exception as exc:                       # keep going
            print('{} failed: {}'.format(name, exc))
    print('\nFigures in', ROOT / 'figures')


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)

    p = sub.add_parser('adoption', help='household adoption of cooling')
    p.add_argument('--climate', choices=list(CLIMATE), default='moderate')
    p.add_argument('--seeds', type=int, default=15)
    p.set_defaults(func=cmd_adoption)

    p = sub.add_parser('policies', help='the seven policy scenarios')
    p.add_argument('--climate', choices=list(CLIMATE), default='moderate')
    p.add_argument('--seeds', type=int, default=5)
    p.set_defaults(func=cmd_policies)

    p = sub.add_parser('optimum', help='the least cost pathway')
    p.add_argument('--climate', choices=list(CLIMATE), default='moderate')
    p.add_argument('--passive', choices=['none', 'low', 'high'],
                   default='none', help='passive measure package')
    p.set_defaults(func=cmd_optimum)

    p = sub.add_parser('range', help='the spread the behavioural model can '
                                     'produce, 25 settings under two climates')
    p.add_argument('--blocks', nargs='*', choices=list('ABCDE'),
                   help='run only part of the grid, default all of it')
    p.set_defaults(func=cmd_range)

    p = sub.add_parser('calibrate', help='refit the two fitted parameters')
    p.set_defaults(func=cmd_calibrate)

    p = sub.add_parser('figures', help='the figures of the paper')
    p.set_defaults(func=cmd_figures)

    args = ap.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
