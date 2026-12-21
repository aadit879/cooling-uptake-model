"""
ZSP Data: Loads and preprocesses Zählsprengel (census tract) data.

Data source: Friesenecker et al. (2025) Vienna Urban Heat Study
File: Data/Socio_economic data/vienna_zsp_merged.gpkg

Key variables:
- pN_NetIncLow_19: % low income households (2019)
- HD_Hist_2019: Hot days (>30°C) historical 2019
- pAGE19_65ymore: % population 65+ years
- POP_TOT19: Total population 2019
"""

import geopandas as gpd
import pandas as pd
import numpy as np
from pathlib import Path

# =============================================================================
# PATHS
# =============================================================================

ZSP_DATA_PATH = Path(__file__).parent.parent.parent / 'Data' / 'Socio_economic data' / 'vienna_zsp_merged.gpkg'


# =============================================================================
# INCOME MAPPING
# =============================================================================

# Map pN_NetIncLow_19 (% low income) to income categories
# Based on Vienna distribution from ZSP data
def map_income_from_low_income_pct(pct_low_income):
    """
    Map low income percentage to income category.

    Args:
        pct_low_income: Percentage of low-income households in ZSP (0-100)

    Returns:
        'low', 'mid', or 'high' income category
    """
    if pct_low_income >= 45:
        return 'low'
    elif pct_low_income >= 30:
        return 'mid'
    else:
        return 'high'


# Real per-tract income shares (integrated 2026-10-23). Source:
# Data/Socio_economic data/140926/Data_4_aadit_Income_140926.xlsx (Friesenecker,
# census-based, confidential - the folder is gitignored, hence the runtime
# read with a documented fallback). Replaces the former citywide 60/40
# mid/high split of the non-low remainder, which overstated the high-income
# share by ~8 pp citywide (24% assumed vs 16.1% observed) and forced the
# SAME mid/high ratio on every tract while the observed high-income share
# spans 0-60%. The low shares of the two sources agree (39.3 vs 40.2
# citywide), so the low-income geography is unchanged.
USE_REAL_INCOME_SHARES = True
_INCOME_XLSX = (Path(__file__).parent.parent.parent / 'Data' / 'Socio_economic data'
                / '140926' / 'Data_4_aadit_Income_140926.xlsx')
_REAL_INCOME = None


def _load_real_income():
    """{tract id: {'low','mid','high'}} for tracts with valid shares."""
    global _REAL_INCOME
    if _REAL_INCOME is None:
        _REAL_INCOME = {}
        if USE_REAL_INCOME_SHARES and _INCOME_XLSX.exists():
            df = pd.read_excel(_INCOME_XLSX,
                               usecols=['shp19_id', 'pLowInc', 'pMedInc',
                                        'pHighInc'])
            for r in df.itertuples(index=False):
                tot = r.pLowInc + r.pMedInc + r.pHighInc
                if 99 <= tot <= 101:          # 33 empty tracts sum to 0
                    _REAL_INCOME[int(r.shp19_id)] = {
                        'low': r.pLowInc / tot,
                        'mid': r.pMedInc / tot,
                        'high': r.pHighInc / tot}
            print(f"Income shares: real per-tract data for "
                  f"{len(_REAL_INCOME)} tracts "
                  f"(Data_4_aadit_Income_140926.xlsx)")
        else:
            print("Income shares: 60/40 FALLBACK rule (real data off or "
                  "file missing)")
    return _REAL_INCOME


def get_income_distribution(pct_low_income, zsp_id=None):
    """Income-class distribution of a tract.

    Primary: the tract's observed low/mid/high shares (see above).
    Fallback (tract not in the file, or USE_REAL_INCOME_SHARES = False):
    the historical rule - observed low share, remainder split 60/40
    mid/high (ASSUMPTION, known high bias).
    """
    if zsp_id is not None:
        real = _load_real_income().get(int(zsp_id))
        if real is not None:
            return dict(real)
    p_low = min(pct_low_income / 100, 1.0)
    p_remaining = 1 - p_low

    return {
        'low': p_low,
        'mid': p_remaining * 0.6,
        'high': p_remaining * 0.4
    }


# =============================================================================
# VULNERABILITY MAPPING
# =============================================================================

def get_age_vulnerability_distribution(pct_elderly):
    """
    Get age vulnerability distribution based on % population 65+.

    Args:
        pct_elderly: Percentage of population 65+ years

    Returns:
        Dict with probabilities for each vulnerability level
    """
    if pct_elderly >= 25:
        return {'low': 0.30, 'medium': 0.40, 'high': 0.30}
    elif pct_elderly >= 18:
        return {'low': 0.40, 'medium': 0.40, 'high': 0.20}
    else:
        return {'low': 0.55, 'medium': 0.35, 'high': 0.10}


# =============================================================================
# DATA LOADING
# =============================================================================

def load_zsp_data():
    """
    Load ZSP data from geopackage.

    Returns:
        GeoDataFrame with ZSP data
    """
    if not ZSP_DATA_PATH.exists():
        raise FileNotFoundError(f"ZSP data not found: {ZSP_DATA_PATH}")

    gdf = gpd.read_file(ZSP_DATA_PATH)
    return gdf


def get_zsp_summary(gdf):
    """Print summary of ZSP data."""
    print("\n=== ZSP Data Summary ===")
    print(f"Total ZSPs: {len(gdf)}")
    print(f"Districts: {gdf['BEZ_ID'].nunique()}")

    print("\nKey variables:")
    for col in ['pN_NetIncLow_19', 'HD_Hist_2019', 'pAGE19_65ymore', 'POP_TOT19']:
        if col in gdf.columns:
            print(f"  {col}: {gdf[col].min():.1f} - {gdf[col].max():.1f} (mean {gdf[col].mean():.1f})")


def select_test_zsps(gdf, district_id=5, n_zsps=10):
    """
    Select a subset of adjacent ZSPs for testing.

    Args:
        gdf: GeoDataFrame with all ZSPs
        district_id: District to select from (default 5 = Margareten)
        n_zsps: Number of ZSPs to select

    Returns:
        GeoDataFrame with selected ZSPs
    """
    district_zsps = gdf[gdf['BEZ_ID'] == district_id].copy()

    if len(district_zsps) < n_zsps:
        print(f"Warning: District {district_id} only has {len(district_zsps)} ZSPs")
        return district_zsps

    return district_zsps.head(n_zsps).copy()


def find_adjacent_zsps(gdf):
    """
    Find adjacent ZSPs using spatial relationships.

    Args:
        gdf: GeoDataFrame with ZSPs

    Returns:
        Dict mapping ZGEB_ID -> list of adjacent ZGEB_IDs
    """
    adjacency = {}

    for idx, row in gdf.iterrows():
        zsp_id = row['ZGEB_ID']
        # Find ZSPs that touch this one
        neighbors = gdf[gdf.geometry.touches(row.geometry)]['ZGEB_ID'].tolist()
        adjacency[zsp_id] = neighbors

    return adjacency


def prepare_zsp_for_simulation(gdf):
    """
    Prepare ZSP data for use in simulation.

    Extracts relevant columns and adds derived attributes.

    Args:
        gdf: GeoDataFrame with ZSPs

    Returns:
        Dict mapping ZGEB_ID -> ZSP attributes dict
    """
    zsp_data = {}
    skipped = 0

    for _, row in gdf.iterrows():
        zsp_id = row['ZGEB_ID']

        # Get raw values
        pct_low_income = row.get('pN_NetIncLow_19', 35.0)
        hot_days = row.get('HD_Hist_2019', 25.0)
        pct_elderly = row.get('pAGE19_65ymore', 18.0)
        population = row.get('POP_TOT19', 1000)

        # Skip tracts without census data (parks, industry, water) -
        # nothing to simulate there
        if pd.isna(pct_low_income) or pd.isna(hot_days):
            skipped += 1
            continue

        # Climate projection anchors per tract (fallback: no warming)
        hd_45_2030 = row.get('HD_RCP45_2030', hot_days)
        hd_45_2050 = row.get('HD_RCP45_2050', hot_days)
        hd_85_2030 = row.get('HD_RCP85_2030', hot_days)
        hd_85_2050 = row.get('HD_RCP85_2050', hot_days)

        # Income projection anchors per tract: projected % low-income
        # households under SSP2 (same geopackage, pN_NetIncLow_30/40/50_SSP2;
        # fallback: frozen at the 2019 share)
        def _num(col):
            v = row.get(col, pct_low_income)
            return pct_low_income if pd.isna(v) else float(v)
        pct_low_income_proj = {
            2019: float(pct_low_income),
            2030: _num('pN_NetIncLow_30_SSP2'),
            2040: _num('pN_NetIncLow_40_SSP2'),
            2050: _num('pN_NetIncLow_50_SSP2'),
        }

        # Derive distributions
        income_dist = get_income_distribution(pct_low_income, zsp_id)
        age_vuln_dist = get_age_vulnerability_distribution(pct_elderly)

        zsp_data[zsp_id] = {
            'zsp_id': zsp_id,
            'district_id': row.get('BEZ_ID', 0),
            'population': population,
            # Raw values
            'pct_low_income': pct_low_income,
            'hot_days': hot_days,
            'pct_elderly': pct_elderly,
            # Climate projection anchors {scenario: {year: hot_days}}
            'hot_days_proj': {
                'RCP45': {2019: hot_days, 2030: hd_45_2030, 2050: hd_45_2050},
                'RCP85': {2019: hot_days, 2030: hd_85_2030, 2050: hd_85_2050},
            },
            # Income projection anchors (SSP2): {year: % low income}
            'pct_low_income_proj': pct_low_income_proj,
            # Derived distributions
            'income_distribution': income_dist,
            'age_vulnerability_distribution': age_vuln_dist,
            # Geometry for neighbor finding
            'geometry': row.geometry,
        }

    if skipped:
        print(f"Skipped {skipped} tracts without census data (parks, industry, water)")

    return zsp_data


# =============================================================================
# CLIMATE DATA
# =============================================================================

def get_hot_days_by_year(zsp_data, year, scenario='RCP45'):
    """
    Get hot days for a ZSP in a given year.

    Uses historical data for 2019-2025, then RCP projections.

    Args:
        zsp_data: Dict with ZSP attributes (from prepare_zsp_for_simulation)
        year: Year to get hot days for
        scenario: 'RCP45' or 'RCP85'

    Returns:
        Number of hot days
    """
    # For now, use linear interpolation between historical and projected
    # This should be updated when we have actual yearly projections

    hot_days_2019 = zsp_data.get('hot_days', 25.0)

    # Simplified projection: ~1% increase per year
    years_from_baseline = year - 2019
    if scenario == 'RCP85':
        annual_increase = 0.02  # 2% per year for RCP8.5
    else:
        annual_increase = 0.01  # 1% per year for RCP4.5

    return hot_days_2019 * (1 + annual_increase * years_from_baseline)


# =============================================================================
# MAIN / TEST
# =============================================================================

if __name__ == "__main__":
    # Load data
    print("Loading ZSP data...")
    gdf = load_zsp_data()
    get_zsp_summary(gdf)

    # Select test region
    print("\nSelecting test ZSPs (District 5)...")
    test_zsps = select_test_zsps(gdf, district_id=5, n_zsps=10)

    print("\nTest ZSPs:")
    cols = ['ZGEB_ID', 'BEZ_ID', 'POP_TOT19', 'pN_NetIncLow_19', 'HD_Hist_2019', 'pAGE19_65ymore']
    print(test_zsps[cols].to_string())

    # Find adjacency
    print("\nFinding adjacent ZSPs...")
    adjacency = find_adjacent_zsps(test_zsps)
    for zsp_id, neighbors in adjacency.items():
        print(f"  {zsp_id}: {len(neighbors)} neighbors")

    # Prepare for simulation
    print("\nPreparing data for simulation...")
    zsp_dict = prepare_zsp_for_simulation(test_zsps)

    # Show example
    example_id = list(zsp_dict.keys())[0]
    print(f"\nExample ZSP ({example_id}):")
    for k, v in zsp_dict[example_id].items():
        if k != 'geometry':
            print(f"  {k}: {v}")
