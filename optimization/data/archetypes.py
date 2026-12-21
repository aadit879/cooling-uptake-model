"""Building archetype definitions - loaded from 5RC output."""

import os

import pandas as pd
from pathlib import Path

# Residential building prefixes
RESIDENTIAL_PREFIXES = ['SFH', 'MFH']

# Dwellings per building, citywide averages from the MA20-derived dwelling factors
# (Geodaten/processed_files/dwelling_factors.csv - the same file the ABM simulation
# uses, so both models report dwelling-level adoption). Dwelling-scale technologies
# (portable/split AC) are sized and priced per dwelling; building-scale ones
# (central AC, heat pump) keep the whole-building peak.
DWELLINGS_PER_BUILDING = {
    'MFH_2_Mehrfamilienwohngebaeude_grosz': 42.6,
    'MFH_1_Mehrfamilienwohngebaeude_klein': 9.0,
    'SFHdh': 1.5,
    'SFHsdh': 1.5,
}


def dwellings_per_building(building_category):
    """Dwellings per building for a residential category; 1 for everything else."""
    return DWELLINGS_PER_BUILDING.get(building_category.strip(), 1.0)

def is_residential(building_category):
    """Check if building category is residential."""
    return any(building_category.startswith(prefix) for prefix in RESIDENTIAL_PREFIXES)

# Paths to 5RC files
# Which 5RC run set to read (CLIMATE_REGION env var, default 'vienna').
# Must match the LOCATION used in 5RC/Cooling/run_passive_scenarios.py:
#   vienna  -> output_vienna  (Vienna weather, incl. urban heat island)
#   austria -> output_austria (Austria-average weather)
CLIMATE_REGION = os.environ.get('CLIMATE_REGION', 'vienna').lower()
_5RC = Path(__file__).parent.parent.parent / '5RC' / 'Cooling' / 'projects'
OUTPUT_DIR = _5RC / 'AUT_2020_cooling' / f'output_{CLIMATE_REGION}'
OUTPUT_DIR_NOCOOLING = _5RC / 'AUT_2020_Nocooling' / f'output_{CLIMATE_REGION}'
# ---------------------------------------------------------------------------
# Region of the building stock (STOCK_REGION env var, default 'vienna')
#
# The 5RC input file carries AUSTRIA-wide building counts, but the model is run
# with Vienna weather and calibrated against Vienna adoption statistics. With
# STOCK_REGION=vienna the per-category counts are rescaled to Vienna's actual
# stock (MA20 building inventory, Geodaten/processed_files/buildings_per_zsp.csv,
# the same source the ABM simulation uses); physics, vintage split, income shares
# and dwelling factors are untouched. Rescaled totals reproduce Vienna's ~1.07 M
# dwellings. STOCK_REGION=austria keeps the raw Austrian counts.
#
# Vienna reports a single SFH class; the model separates detached from
# semi-detached, so the SFH total is split with the ratio already present in the
# input data (no new assumption beyond that).
VIENNA_STOCK = {           # residential buildings, MA20 inventory
    'SFH': 58783,
    'MFH_1_Mehrfamilienwohngebaeude_klein': 36447,
    'MFH_2_Mehrfamilienwohngebaeude_grosz': 15467,
}
# Non-residential: the MA20 inventory reports a single lumped count (5,576 buildings)
# with no split into the 16 categories the model uses. PROXY: scale all non-residential
# categories by one factor, i.e. assume Vienna's non-residential composition resembles
# Austria's. Crude but far better than Austrian absolute counts; the paper's scope is
# residential, so non-residential totals are reported separately and not mixed in.
VIENNA_NONRES_BUILDINGS = 5576
STOCK_REGION = os.environ.get('STOCK_REGION', 'vienna').lower()


def vienna_stock_factors(df):
    """{building_category: scale factor} mapping Austrian counts to Vienna totals."""
    cat = df['building_category'].str.strip()
    totals = df.groupby(cat)['number_of_buildings'].sum()
    factors = {}
    sfh_cats = [c for c in totals.index if c.startswith('SFH')]
    sfh_total = totals[sfh_cats].sum()
    for c in sfh_cats:                      # Vienna SFH split by the input ratio
        factors[c] = VIENNA_STOCK['SFH'] / sfh_total if sfh_total else 1.0
    for c, n in VIENNA_STOCK.items():
        if c != 'SFH' and c in totals.index:
            factors[c] = n / totals[c]
    nonres_cats = [c for c in totals.index if not is_residential(c)]
    nonres_total = totals[nonres_cats].sum()
    if nonres_total:
        f = VIENNA_NONRES_BUILDINGS / nonres_total      # uniform proxy, see header
        for c in nonres_cats:
            factors[c] = f
    return factors


BUILDING_INPUT_PATH = Path(__file__).parent.parent.parent / '5RC' / 'Cooling' / 'projects' / 'AUT_2020_cooling' / 'input' / 'OperationScenario_Component_Building.csv'

# Climate model to use (set via environment variable or default)
CLIMATE_MODEL = os.environ.get('CLIMATE_MODEL', 'ICHEC_RCP85')  # Options: ICHEC_RCP45, ICHEC_RCP85, MOHC_RCP85

# Passive-measure scenario (Option A: exogenous, renovation-coupled uptake).
# 'none' = no passive measures; 'low'/'high' = renovators adopt that package.
# The passive share of the stock grows with the renovation rate; archetype demand
# seen by the optimizer is the stock-weighted blend of baseline and package runs.
PASSIVE_SCENARIO = os.environ.get('PASSIVE_SCENARIO', 'none')  # 'none' | 'low' | 'high'
RENOVATION_RATE = float(os.environ.get('RENOVATION_RATE', '0.015'))  # share of stock renovated per year (INVERT AUT scenario: ~1.3-1.6%/yr; see P2a compiled_renovated_heatedgfa_m2.csv)
PASSIVE_START_YEAR = 2025

# Demand fields blended between baseline and package archetypes
PASSIVE_BLEND_FIELDS = [
    'peak_cooling_kW', 'overheating_hours', 'overheating_hours_no_cooling',
    'overheating_kh_no_cooling',
    'kh_unmet_by_100', 'kh_unmet_by_75', 'kh_unmet_by_50', 'kh_unmet_by_25',
    'hours_with_cooling',
    'hours_unmet_by_100', 'hours_unmet_by_75', 'hours_unmet_by_50', 'hours_unmet_by_25',
    'cooling_kwh_by_100', 'cooling_kwh_by_75', 'cooling_kwh_by_50', 'cooling_kwh_by_25',
]


def get_passive_share(year):
    """Cumulative share of the stock carrying the passive package (renovation-coupled)."""
    if PASSIVE_SCENARIO == 'none':
        return 0.0
    return min(1.0, max(0.0, RENOVATION_RATE * (year - PASSIVE_START_YEAR)))

# Climate period paths
def get_cooling_summary_path(climate_model, period):
    """Get path to cooling summary for a climate model and period."""
    return OUTPUT_DIR / f'{climate_model}_{period}' / 'cooling_summary.csv'

def get_nocooling_summary_path(climate_model, period):
    """Get path to no-cooling summary for a climate model and period."""
    return OUTPUT_DIR_NOCOOLING / f'{climate_model}_{period}' / 'cooling_summary.csv'

# For backward compatibility
COOLING_SUMMARY_PATH = get_cooling_summary_path(CLIMATE_MODEL, 'present')


def load_building_data():
    """Load building data from input file, aggregated by building type."""
    df = pd.read_csv(BUILDING_INPUT_PATH)

    # Aggregate by building_category: sum stock, weighted avg construction year
    data = {}
    for bldg_type in df['building_category'].unique():
        subset = df[df['building_category'] == bldg_type]
        total_stock = subset['number_of_buildings'].sum()
        # Weighted average construction year
        avg_year = (subset['construction_period_start'] * subset['number_of_buildings']).sum() / total_stock
        data[bldg_type] = {
            'construction_year': int(avg_year),
            'stock': total_stock
        }
    return data


def load_archetypes(cooling_summary_path=None, nocooling_summary_path=None):
    """Load archetypes from 5RC cooling summary CSV - one archetype per building_id (80 total)."""
    if cooling_summary_path is None:
        cooling_summary_path = COOLING_SUMMARY_PATH

    df_cooling = pd.read_csv(cooling_summary_path)
    df_building = pd.read_csv(BUILDING_INPUT_PATH)

    # Stock region: rescale Austrian building counts to Vienna (see header)
    if STOCK_REGION == 'vienna':
        _factors = vienna_stock_factors(df_building)
    else:
        _factors = {}

    def stock_factor(category):
        return _factors.get(category.strip(), 1.0)

    # Load no-cooling data for overheating hours
    df_nocooling = None
    if nocooling_summary_path and Path(nocooling_summary_path).exists():
        df_nocooling = pd.read_csv(nocooling_summary_path)

    # Merge cooling data with building stock
    df = df_cooling.merge(
        df_building[['ID_Building', 'building_category', 'number_of_buildings', 'construction_period_start', 'construction_period_end']],
        left_on='building_id',
        right_on='ID_Building',
        how='left'
    )

    # Keep each row as separate archetype (80 archetypes)
    archetypes = {}
    for _, row in df.iterrows():
        # Use building_category + construction_period as unique key
        building_category = row['building_category'].strip()
        period_start = int(row['construction_period_start'])
        period_end = int(row['construction_period_end'])
        arch_id = f"{building_category}_{period_start}"

        # For non-residential: scale minimums by floor area
        is_res = is_residential(building_category)
        floor_area = row['floor_area_m2']

        if is_res:
            peak_kW = row['peak_cooling_kW']
            hours_cooling = row['hours_with_cooling']
            kwh_100 = row['cooling_kwh_by_100']
            kwh_75 = row['cooling_kwh_by_75']
            kwh_50 = row['cooling_kwh_by_50']
            kwh_25 = row['cooling_kwh_by_25']
        else:
            # Non-residential: scale by floor area
            min_peak_kW = floor_area * 0.03  # 30 W/m² typical commercial
            peak_kW = max(row['peak_cooling_kW'], min_peak_kW)
            min_hours = 50 + floor_area / 50  # larger buildings = more hours
            hours_cooling = max(row['hours_with_cooling'], min_hours)
            # Cooling energy: peak * hours * 0.5 load factor
            min_kwh = min_peak_kW * min_hours * 0.5
            kwh_100 = max(row['cooling_kwh_by_100'], min_kwh)
            kwh_75 = max(row['cooling_kwh_by_75'], min_kwh * 0.75)
            kwh_50 = max(row['cooling_kwh_by_50'], min_kwh * 0.50)
            kwh_25 = max(row['cooling_kwh_by_25'], min_kwh * 0.25)

        archetypes[arch_id] = {
            'name': arch_id,
            'building_category': building_category,
            'dwellings_per_building': dwellings_per_building(building_category),
            'construction_period_start': period_start,
            'construction_period_end': period_end,
            'is_residential': is_res,
            'stock': row['number_of_buildings'] * stock_factor(row['building_category']),
            'peak_cooling_kW': peak_kW,
            'overheating_hours': row['overheating_hours'],
            'floor_area_m2': floor_area,
            'construction_year': period_start,
            'is_new': period_start >= 1981,
            'hours_with_cooling': hours_cooling,
            'hours_unmet_by_100': row['hours_unmet_by_100'],
            'hours_unmet_by_75': row['hours_unmet_by_75'],
            'hours_unmet_by_50': row['hours_unmet_by_50'],
            'hours_unmet_by_25': row['hours_unmet_by_25'],
            'cooling_kwh_by_100': kwh_100,
            'cooling_kwh_by_75': kwh_75,
            'cooling_kwh_by_50': kwh_50,
            'cooling_kwh_by_25': kwh_25,
        }

        # Add no-cooling overheating hours if available.
        # Non-residential gets the same floor as hours_with_cooling: a building cannot
        # be uncomfortable for fewer hours without cooling than it needs cooling with it.
        avg_exceedance = 2.5  # K, fallback when no no-cooling run exists
        if df_nocooling is not None:
            nocool_row = df_nocooling[df_nocooling['building_id'] == row['building_id']]
            if len(nocool_row) > 0:
                overheat_nc = nocool_row.iloc[0]['overheating_hours']
                kh_raw = nocool_row.iloc[0].get('overheating_kh', None)
                if kh_raw is not None and overheat_nc > 0:
                    avg_exceedance = kh_raw / overheat_nc
                if not is_res:
                    overheat_nc = max(overheat_nc, hours_cooling)
            else:
                overheat_nc = hours_cooling
        else:
            overheat_nc = hours_cooling

        archetypes[arch_id]['overheating_hours_no_cooling'] = overheat_nc
        # Degree-hour (Kh) discomfort metrics. The no-cooling Kh is measured directly;
        # capacity-level unmet Kh is approximated as unmet hours x the archetype's mean
        # exceedance (the 5RC cannot simulate capacity-limited room temperatures).
        archetypes[arch_id]['avg_exceedance_K'] = avg_exceedance
        archetypes[arch_id]['overheating_kh_no_cooling'] = overheat_nc * avg_exceedance
        for c in (100, 75, 50, 25):
            kh_col = f'kh_unmet_by_{c}'
            if kh_col in row.index and pd.notna(row[kh_col]):
                # physics-based: hourly capacity deficit / building heat-loss coefficient
                archetypes[arch_id][kh_col] = row[kh_col]
            else:
                # fallback: unmet hours x mean exceedance
                archetypes[arch_id][kh_col] = archetypes[arch_id][f'hours_unmet_by_{c}'] * avg_exceedance

    return archetypes

# Load archetypes for each climate period
ARCHETYPES_PRESENT = load_archetypes(get_cooling_summary_path(CLIMATE_MODEL, 'present'), get_nocooling_summary_path(CLIMATE_MODEL, 'present'))
ARCHETYPES_2050 = load_archetypes(get_cooling_summary_path(CLIMATE_MODEL, '2050'), get_nocooling_summary_path(CLIMATE_MODEL, '2050'))
ARCHETYPES_2080 = load_archetypes(get_cooling_summary_path(CLIMATE_MODEL, '2080'), get_nocooling_summary_path(CLIMATE_MODEL, '2080'))

# Package-variant archetypes (folders {climate}_{period}_passive_{low|high} from the 5RC runs)
def _load_passive_archetypes(package):
    result = {}
    for period in ['present', '2050', '2080']:
        cooling = OUTPUT_DIR / f'{CLIMATE_MODEL}_{period}_passive_{package}' / 'cooling_summary.csv'
        nocooling = OUTPUT_DIR_NOCOOLING / f'{CLIMATE_MODEL}_{period}_passive_{package}' / 'cooling_summary.csv'
        result[period] = load_archetypes(cooling, nocooling)
    return result

ARCHETYPES_PASSIVE = {}
if PASSIVE_SCENARIO in ('low', 'high'):
    ARCHETYPES_PASSIVE = _load_passive_archetypes(PASSIVE_SCENARIO)
    print(f"Passive scenario '{PASSIVE_SCENARIO}' active: renovation rate {RENOVATION_RATE:.1%}/yr from {PASSIVE_START_YEAR}")

_BLEND_CACHE = {}


def _blend_row(base_row, pkg_row, share):
    row = dict(base_row)
    for field in PASSIVE_BLEND_FIELDS:
        if field in row and field in pkg_row:
            row[field] = (1 - share) * base_row[field] + share * pkg_row[field]
    return row


# --- Renovation cohorts (residential) -------------------------------------------
# Residential archetypes are split into renovation vintages: the buildings renovated
# in wave year Y form their own cohort that carries the FULL passive-package demand
# from Y onward (baseline before Y). This replaces demand-averaging, which diluted
# the package effect below every adoption margin. Non-residential keeps the
# stock-share blend. Cohort stock slices are static (a cohort is the same physical
# buildings over its whole life), so LP semantics are unchanged.
RENO_WAVE_STEP = 10   # years per vintage (granularity vs model size)
MIN_RENO_AGE = 30     # buildings younger than this are not (facade-)renovated yet
COHORT_SEP = '__ren'


def _reno_waves_for(row):
    """[(wave_year, share_of_parent_stock)] for one archetype: uniform rate,
    cumulative capped at 1, first wave no earlier than construction + MIN_RENO_AGE."""
    earliest = row.get('construction_period_end', 1980) + MIN_RENO_AGE
    waves = []
    cum = 0.0
    share = RENOVATION_RATE * RENO_WAVE_STEP
    y = PASSIVE_START_YEAR + 5  # first possible completed wave
    while cum < 1.0 - 1e-9 and y <= 2095:
        if y >= earliest:
            s = min(share, 1.0 - cum)
            waves.append((y, s))
            cum += s
        y += RENO_WAVE_STEP
    return waves


def _expand_with_cohorts(registry):
    """Static registry expansion: split each residential archetype into
    never-renovated parent + one cohort per (age-gated) renovation wave."""
    if not ARCHETYPES_PASSIVE:
        return registry
    expanded = {}
    for a, row in registry.items():
        if not row.get('is_residential', True):
            expanded[a] = row
            continue
        waves = _reno_waves_for(row)
        never = 1.0 - sum(s for _, s in waves)
        parent = dict(row)
        parent['stock'] = row['stock'] * max(never, 0.0)
        expanded[a] = parent
        for wave_year, share in waves:
            cohort = dict(row)
            cohort_id = f'{a}{COHORT_SEP}{wave_year}'
            cohort['name'] = cohort_id
            cohort['stock'] = row['stock'] * share
            cohort['reno_year'] = wave_year
            expanded[cohort_id] = cohort
    return expanded

# Static registry (expanded with renovation cohorts when a passive scenario is active;
# with PASSIVE_SCENARIO=none this is exactly ARCHETYPES_PRESENT)
ARCHETYPES = _expand_with_cohorts(ARCHETYPES_PRESENT)

# Climate periods mapping
CLIMATE_PERIODS = {
    'present': (2025, 2035),
    '2050': (2040, 2060),
    '2080': (2065, 2100),
}

def get_climate_period(year):
    """Get climate period for a given optimization year."""
    if year <= 2035:
        return 'present'
    elif year <= 2060:
        return '2050'
    else:
        return '2080'

def get_archetypes_for_year(year):
    """Get archetypes dict for a given optimization year.

    Option A with renovation cohorts: residential archetypes are split into
    vintages; a cohort renovated in wave year Y carries baseline demand before Y
    and the FULL passive-package demand from Y onward (its stock slice is static).
    Non-residential archetypes use the stock-share blend. Passive uptake stays
    exogenous (renovation-coupled), not a decision variable.
    """
    period = get_climate_period(year)
    base = {'present': ARCHETYPES_PRESENT, '2050': ARCHETYPES_2050, '2080': ARCHETYPES_2080}[period]
    if not ARCHETYPES_PASSIVE:
        return base
    key = (period, year)
    if key in _BLEND_CACHE:
        return _BLEND_CACHE[key]

    pkg = ARCHETYPES_PASSIVE[period]
    share = get_passive_share(year)
    out = {}
    for a, row in base.items():
        if not row.get('is_residential', True):
            out[a] = _blend_row(row, pkg[a], share)
            continue
        waves = _reno_waves_for(row)
        never = 1.0 - sum(s for _, s in waves)
        parent = dict(row)
        parent['stock'] = row['stock'] * max(never, 0.0)
        out[a] = parent
        for wave_year, wave_share in waves:
            cohort_id = f'{a}{COHORT_SEP}{wave_year}'
            src = pkg[a] if year >= wave_year else row
            cohort = dict(src)
            cohort['name'] = cohort_id
            cohort['stock'] = row['stock'] * wave_share
            cohort['reno_year'] = wave_year
            out[cohort_id] = cohort
    _BLEND_CACHE[key] = out
    return out

# Segment distribution varies by archetype
def generate_archetype_shares(archetypes):
    """Generate segment shares per archetype.

    Residential: income-based segments (high/mid/low)
    Non-residential: single segment (all in 'high' which represents the whole building stock)
    """
    shares = {}
    for arch, data in archetypes.items():
        if not data.get('is_residential', True):
            # Non-residential: single segment (100% in 'high')
            shares[arch] = {'high': 1.0, 'mid': 0.0, 'low': 0.0}
        else:
            # Residential: income-based segments
            year = data.get('construction_year', 1980)
            if year < 1970:
                # Old buildings: more low-income residents
                shares[arch] = {'high': 0.15, 'mid': 0.40, 'low': 0.45}
            elif year >= 2000:
                # New buildings: more high-income residents
                shares[arch] = {'high': 0.35, 'mid': 0.45, 'low': 0.20}
            else:
                # Middle-age buildings: balanced
                shares[arch] = {'high': 0.25, 'mid': 0.45, 'low': 0.30}
    return shares

ARCHETYPE_SHARES = generate_archetype_shares(ARCHETYPES)

# Diffusion rate multipliers per archetype
# Residential: based on construction year (old buildings adopt slower)
# Non-residential: faster adoption (business decisions are quicker)
def generate_diffusion_multipliers(archetypes):
    """Generate diffusion rate multipliers based on building type and construction year."""
    multipliers = {}
    for arch, data in archetypes.items():
        if not data.get('is_residential', True):
            # Non-residential: base rate by size (groß/klein)
            category = data.get('building_category', '')
            if 'groß' in category or 'grosz' in category:
                base = 2.0  # Large buildings: fast adoption
            elif 'klein' in category:
                base = 1.2  # Small buildings: slower adoption
            else:
                base = 1.5  # Other: medium

            # Adjustment by building type
            if 'PriOffi' in category or 'PubOff' in category:
                adj = 0.2  # Offices: highest priority
            elif 'Health' in category or 'HotRest' in category:
                adj = 0.1  # Health, Hotels: high priority
            elif 'Industry' in category:
                adj = -0.2  # Industry: lower priority
            else:
                adj = 0.0  # Retail, Education, Others: baseline

            multipliers[arch] = base + adj
        else:
            # Residential: based on construction year
            year = data.get('construction_year', 1980)
            if year < 1945:
                multipliers[arch] = 0.5   # Very old: 50% of base rate
            elif year < 1970:
                multipliers[arch] = 0.6   # Old: 60% of base rate
            elif year < 1990:
                multipliers[arch] = 0.8   # Moderate: 80% of base rate
            elif year < 2000:
                multipliers[arch] = 1.0   # Normal: 100% of base rate
            else:
                multipliers[arch] = 1.3   # New: 130% of base rate
    return multipliers

DIFFUSION_MULTIPLIERS = generate_diffusion_multipliers(ARCHETYPES)
