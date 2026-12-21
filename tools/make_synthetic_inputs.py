"""Generate synthetic stand ins for the input files that cannot be published.

The register data behind the Vienna results was provided for scientific use and
is not redistributable. This script writes files with the same structure and
plausible magnitudes so that the whole chain runs without them.

The output is not Vienna. Results produced from it do not reproduce the paper.

    python tools/make_synthetic_inputs.py [--tracts 300] [--seed 0]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BTYPES = ['SFH', 'MFH_small', 'MFH_large']
AGE_BANDS = ['pre1945', '1945_1980', '1981_2000', 'post2000']


def tract_table(n_tracts, rng):
    """Building counts, income share and hot days per tract."""
    ids = [f'{i:05d}' for i in range(1, n_tracts + 1)]
    pop = rng.integers(800, 2500, n_tracts)
    # low income share: centred on a quarter, bounded away from the extremes
    low = np.clip(rng.normal(0.25, 0.10, n_tracts), 0.05, 0.60).round(3)
    # inner tracts are denser and have fewer single family houses
    density = rng.random(n_tracts)
    sfh = np.where(density < 0.4, rng.integers(40, 200, n_tracts),
                   rng.integers(0, 30, n_tracts))
    mfh_s = rng.integers(10, 120, n_tracts)
    mfh_l = np.where(density > 0.6, rng.integers(10, 60, n_tracts),
                     rng.integers(0, 15, n_tracts))
    mixed = rng.integers(0, 20, n_tracts)
    nonres = rng.integers(0, 25, n_tracts)
    other = rng.integers(0, 10, n_tracts)
    # hot days rise with density, as sealed surfaces do
    hd19 = (18 + 14 * density + rng.normal(0, 1.5, n_tracts)).round(1)
    df = pd.DataFrame({
        'ZGEB_ID': ids,
        'BEZ_ID': rng.integers(1, 24, n_tracts),
        'POP_TOT19': pop,
        'pN_NetIncLow_19': low,
        'HD_Hist_2019': hd19,
        'HD_RCP45_2030': (hd19 * 1.25).round(1),
        'HD_RCP45_2050': (hd19 * 1.60).round(1),
        'HD_RCP85_2030': (hd19 * 1.35).round(1),
        'HD_RCP85_2050': (hd19 * 2.10).round(1),
        'SFH': sfh, 'MFH_small': mfh_s, 'MFH_large': mfh_l,
        'mixed_res': mixed, 'non_res': nonres, 'other': other,
    })
    df['total_res'] = df[BTYPES].sum(axis=1) + df.mixed_res
    df['total_non_res'] = df.non_res + df.other
    df['total_buildings'] = df.total_res + df.total_non_res
    return df


def dwelling_factors(tracts, rng):
    """Dwellings per building, by tract and building type."""
    typical = {'SFH': 1.2, 'MFH_small': 8.0, 'MFH_large': 32.0}
    rows = []
    for _, t in tracts.iterrows():
        for b in BTYPES:
            n = int(t[b])
            if n == 0:
                continue
            f = max(1.0, rng.normal(typical[b], typical[b] * 0.15))
            rows.append({'ZGEB_ID': t.ZGEB_ID, 'btype': b, 'n_buildings': n,
                         'dwellings': int(round(n * f)),
                         'dw_per_building': round(f, 2)})
    df = pd.DataFrame(rows)
    return df


def age_shares(tracts, rng):
    """Construction period shares per tract, summing to one."""
    w = rng.dirichlet([3, 3, 2, 2], len(tracts)).round(3)
    df = pd.DataFrame(w, columns=AGE_BANDS)
    df.insert(0, 'ZGEB_ID', tracts.ZGEB_ID.to_numpy())
    return df


def tenure_table(tracts, rng):
    """Dwelling tenure shares per tract, in percent, summing to 100.

    Column names follow the register extract the model reads: owner occupied
    house and flat, private rent, municipal rent, limited profit rent and
    other legal forms.
    """
    w = rng.dirichlet([1, 2, 3, 2, 1, 0.5], len(tracts)) * 100
    return pd.DataFrame({
        'id': tracts.ZGEB_ID.to_numpy(),
        'pDWE_OWNH_21': w[:, 0].round(1),
        'pDWE_OWND_21': w[:, 1].round(1),
        'pDWE_PRIV_RENT_21': w[:, 2].round(1),
        'pDWE_GEM_RENT_21': w[:, 3].round(1),
        'pDWE_LPHA_RENT_21': w[:, 4].round(1),
        'pDWE_OTH_LEG': w[:, 5].round(1),
    })


def _squares(n, side=500.0, per_row=40):
    """One square polygon per tract, on a grid so that neighbours touch."""
    from shapely.geometry import box
    return [box(500000 + (i % per_row) * side,
                5300000 + (i // per_row) * side,
                500000 + (i % per_row) * side + side,
                5300000 + (i // per_row) * side + side)
            for i in range(n)]


def tract_layer(tracts, rng, path):
    """The geopackage the model reads, tract attributes plus geometry.

    Shares are stored as percentages, 0 to 100, as in the original file.
    """
    import geopandas as gpd
    low_pct = tracts.pN_NetIncLow_19.to_numpy() * 100.0
    n = len(tracts)
    gdf = gpd.GeoDataFrame({
        'ZGEB_ID': tracts.ZGEB_ID.to_numpy(),
        'BEZ_ID': tracts.BEZ_ID.to_numpy(),
        'POP_TOT19': tracts.POP_TOT19.to_numpy(),
        'pN_NetIncLow_19': low_pct.round(1),
        'pAGE19_65ymore': np.clip(rng.normal(18, 5, n), 5, 35).round(1),
        'HD_Hist_2019': tracts.HD_Hist_2019.to_numpy(),
        'HD_RCP45_2030': tracts.HD_RCP45_2030.to_numpy(),
        'HD_RCP45_2050': tracts.HD_RCP45_2050.to_numpy(),
        'HD_RCP85_2030': tracts.HD_RCP85_2030.to_numpy(),
        'HD_RCP85_2050': tracts.HD_RCP85_2050.to_numpy(),
        # incomes rise under SSP2, so the low income share falls
        'pN_NetIncLow_30_SSP2': (low_pct * 0.92).round(1),
        'pN_NetIncLow_40_SSP2': (low_pct * 0.85).round(1),
        'pN_NetIncLow_50_SSP2': (low_pct * 0.78).round(1),
    }, geometry=_squares(n), crs='EPSG:31256')
    gdf.to_file(path, driver='GPKG')


def income_shares(tracts, rng, path):
    """Income class shares per tract, summing to one."""
    low = tracts.pN_NetIncLow_19.to_numpy()
    rest = 1.0 - low
    high_of_rest = np.clip(rng.normal(0.35, 0.12, len(tracts)), 0.05, 0.8)
    pd.DataFrame({
        'ZGEB_ID': tracts.ZGEB_ID.to_numpy(),
        'share_low': low.round(3),
        'share_mid': (rest * (1 - high_of_rest)).round(3),
        'share_high': (rest * high_of_rest).round(3),
    }).to_excel(path, index=False)


def risk_layer(tracts, rng, path):
    """Heat risk class per tract, with a square geometry for each."""
    import geopandas as gpd
    # risk rises with hot days, as in the published index
    rank = tracts.HD_Hist_2019.rank(pct=True).to_numpy()
    cls = np.clip((rank * 5).astype(int) + 1, 1, 5)
    gdf = gpd.GeoDataFrame({'ZGEB_ID': tracts.ZGEB_ID.to_numpy(),
                            'HRI_Ave_RC': cls},
                           geometry=_squares(len(tracts)), crs='EPSG:31256')
    gdf.to_file(path, driver='GPKG')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tracts', type=int, default=300)
    ap.add_argument('--seed', type=int, default=0)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    geo = ROOT / 'Geodaten' / 'processed_files'
    ma37 = ROOT / 'Data' / 'MA37'
    soc = ROOT / 'Data' / 'Socio_economic data'
    for d in (geo, ma37, soc):
        d.mkdir(parents=True, exist_ok=True)

    tracts = tract_table(args.tracts, rng)
    tracts.to_csv(geo / 'tract_model_input.csv', index=False)
    print(f'  {geo / "tract_model_input.csv"}  ({len(tracts)} tracts)')

    dwf = dwelling_factors(tracts, rng)
    dwf.to_csv(geo / 'dwelling_factors.csv', index=False)
    dwf.to_csv(ma37 / 'derived_dwelling_factors.csv', index=False)
    print(f'  {geo / "dwelling_factors.csv"}  ({len(dwf)} rows)')

    age_shares(tracts, rng).to_csv(ma37 / 'derived_age_shares_tract.csv',
                                   index=False)
    print(f'  {ma37 / "derived_age_shares_tract.csv"}')

    tract_layer(tracts, rng, soc / 'vienna_zsp_merged.gpkg')
    print(f'  {soc / "vienna_zsp_merged.gpkg"}  (the main model input)')

    income_dir = soc / '140926'
    income_dir.mkdir(parents=True, exist_ok=True)
    income_shares(tracts, rng, income_dir / 'Data_4_aadit_Income_140926.xlsx')
    print(f'  {income_dir / "Data_4_aadit_Income_140926.xlsx"}')

    tenure_table(tracts, rng).to_excel(
        income_dir / 'Data_4_aadit_Housing_140926.xlsx', index=False)
    print(f'  {income_dir / "Data_4_aadit_Housing_140926.xlsx"}')

    risk_layer(tracts, rng, soc / 'heat_risk.gpkg')
    print(f'  {soc / "heat_risk.gpkg"}')

    # buildings per tract, used by the optimization to rescale the stock
    tracts[['ZGEB_ID'] + BTYPES].to_csv(geo / 'buildings_per_zsp.csv',
                                       index=False)
    print(f'  {geo / "buildings_per_zsp.csv"}')
    print('\nSynthetic inputs written. These are not Vienna.')


if __name__ == '__main__':
    main()
