"""
ZSP-based Cohort Simulation Model

Simulates cooling adoption at Zählsprengel level using cohorts.
Same TPB logic as individual model, but aggregated for scalability.

Output: ZSP-level adoption rates for spatial visualization.
"""

import math
import numpy as np
import pandas as pd
from pathlib import Path

# Import ZSP data functions
from data.tract_data import (
    load_zsp_data,
    select_test_zsps,
    find_adjacent_zsps,
    prepare_zsp_for_simulation,
)

# =============================================================================
# PARAMETERS (same as simulation_main.py)
# =============================================================================

# TPB coefficients
# CALIBRATED 2026-08-19 (hindcast 2010-2024, 4 sweep rounds, ~32 runs).
# Norm-dominant weights: meta-analytic averages (0.35/0.40/0.20) could not
# reproduce the observed adoption acceleration; SN:A ratio ~2.2 matches the
# only AC-specific TPB study (Kaur, Bedi & Singh 2023: norms ~2x attitude)
# and AC spatial-contagion evidence (Noonan et al. 2013/2015).
# Round 21 (2026-11-10): LITERATURE WEIGHTS IN EVERY YEAR.
# Armitage & Conner (2001), meta-analysis of 185 TPB studies: attitude and
# perceived behavioural control dominate, subjective norm is the weakest of
# the three. The previous 0.25/0.55/0.20 were tuned on the hindcast at a time
# when a bug clipped the attitude heat term to zero, so the sweep had no
# choice but to load the weight onto the neighbour term.
# The past-to-future regime change is carried by lambda instead, which has a
# mechanism behind it (an immature cooling market converting intentions into
# purchases slowly, maturing over time) rather than requiring a claim that
# household psychology changed in 2025.
BETA_ATTITUDE = 0.35
BETA_SUBJECTIVE_NORM = 0.20
BETA_PBC = 0.45

# Round 20 (2026-11-10): REGIME SWITCH on the TPB weights.
# Historically attitude was not the driver of adoption: over 2010-2024 hot
# days jumped around (15, 42, 20, 45) with no trend while adoption rose
# smoothly, so a free fit to the four anchors gives attitude a weight of
# zero and loads everything onto the neighbour term. That is what the
# hindcast weights above encode.
# From 2025 the climate stops fluctuating around a stable mean and starts
# trending, so heat becomes a genuine driver. The projection therefore uses
# the meta-analytic TPB weights instead (Armitage & Conner 2001, 185
# studies: attitude and PBC dominate, subjective norm is weakest).
# This is a regime switch, stated as such, not a free parameter.
BETA_REGIME_SWITCH = False
BETA_SWITCH_YEAR = 2025
BETA_FUTURE = {'A': 0.35, 'SN': 0.20, 'PBC': 0.45}


def tpb_weights(year=None):
    """TPB weights for a given year: hindcast weights before the switch,
    meta-analytic weights after it."""
    if (BETA_REGIME_SWITCH and year is not None
            and year >= BETA_SWITCH_YEAR):
        return BETA_FUTURE['A'], BETA_FUTURE['SN'], BETA_FUTURE['PBC']
    return BETA_ATTITUDE, BETA_SUBJECTIVE_NORM, BETA_PBC

# Scores
INCOME_SCORES = {'low': 0.3, 'mid': 0.6, 'high': 0.9}
# Comfort score: how much a household wants active cooling in an ordinary
# summer, before any extreme heat (adaptive preferences: comfort expectations
# scale with the income class of the building's households). ASSUMPTION -
# no direct source exists for these values. Constrained by: (i) income
# ordering, (ii) attitude (= comfort + heat term, capped at 1.0) must stay
# below saturation through 2050 under RCP4.5 so heat keeps acting on all
# groups; absolute level is absorbed by the calibrated ADOPTION_RATE_SCALE.
# Changed 2026-08-21 from 0.2/0.5/0.9 in two steps:
# - Round 6/7 lowered all values to de-saturate attitude (old values capped
#   high income from day one, mid from ~2035 - the projection ignored most
#   future warming), but that nearly erased the income gradient by 2050
#   (1.4-2.5pp) - hard to defend against energy-poverty evidence.
# - Round 7b (FINAL): high income DELIBERATELY saturated at 0.90 - design
#   choice, not artifact: high-income households want cooling as a comfort
#   standard irrespective of weather; heat pressure drives low/mid (who keep
#   full headroom to 2050). Restores a persistent ~6pp income gradient;
#   hindcast RMSE 0.78pp (best of round). Trade-off vs the flat variant
#   (0.10/0.25/0.45: total 34.4%, gradient 2.5pp) documented in
#   SIMULATION_MODEL_EXPLAINED.md - keep as sensitivity case.
# - Round 17 (2026-11-10): DE-SATURATED. The 0.90 pinned high income attitude
#   at 0.76-0.86 in every year of the hindcast and the projection, so a third
#   of the stock could not respond to heat at all by construction. That is a
#   direct cause of the model's insensitivity to the climate scenario
#   (RCP8.5 - RCP4.5 = 0.46pp at the old settings). Values below keep the
#   income ordering but leave all three groups headroom to 2050.
#   The income gradient is expected to narrow; check it before accepting.
COMFORT_SCORES = {'low': 0.05, 'mid': 0.15, 'high': 0.35}
COMFORT_SCORES_SATURATED = {'low': 0.10, 'mid': 0.30, 'high': 0.90}  # pre-r17

# Comfort-expectation drift (added 2026-09-02). The static scores freeze 2019
# attitudes for 25 years; in reality what counts as normal comfort drifts up
# as AC normalizes (adaptive preferences, generational change, home office).
# From COMFORT_DRIFT_START, low/mid comfort rises linearly by
# COMFORT_DRIFT_PER_YEAR (capped at the high-income standard 0.90, which
# stays fixed - it IS the standard being drifted toward). +0.008/yr means
# by 2050: low 0.10 -> 0.30, mid 0.30 -> 0.50, i.e. the low-income household
# of 2050 wants cooling as much as the mid-income one of today.
# ASSUMPTION - no measurable anchor; scenario parameter, vary in sensitivity
# runs. Starting 2026 keeps the calibrated hindcast bit-identical.
# Round 24 (2026-11-11): per income class, and high income drifts too.
# The single rate with high income frozen meant mid drifted up to 0.35 and
# met high exactly, so the attitude income gradient vanished by 2050. The
# target was never updated when the comfort scores dropped from 0.90 in
# round 17. Rates below keep the ordering and the 0.10 gap at 2050, with low
# income in 2050 reaching where high income started in 2025.
COMFORT_DRIFT_PER_YEAR = {'low': 0.012, 'mid': 0.010, 'high': 0.004}
COMFORT_DRIFT_START = 2026

# Ownership effects (reduces PBC for renters)
OWNERSHIP_EFFECTS = {
    'owner': 1.0,
    'private_renter': 0.35,
    'social_housing': 0.60,
}

# Decision-making ceiling by ownership (% of remaining who CAN consider adoption each year)
# Represents structural barriers (e.g., renters need landlord permission)
DECISION_CEILING = {
    'owner': 0.70,           # Most can decide themselves
    'private_renter': 0.30,  # Need landlord approval
    'social_housing': 0.50,  # Municipality program constraints
}

# Tech-aware tenure barrier (added 2026-08-20). The ceiling and the ownership
# PBC effect represent the permission barrier (landlord consent, condo/
# municipal rules) - but that barrier only exists for FIXED installations
# (split outdoor unit, heat pump, central). A portable AC is a plug-in
# appliance needing no permission from anyone. Both barriers therefore apply
# only to the fixed-installation share of the tech mix the cohort would buy
# (TECH_PREFERENCE by income); the portable share passes unhindered:
#   effective_barrier = portable_share * 1.0 + (1 - portable_share) * barrier
# Consequence: low/mid-income cohorts (55-90% portable buyers) face a much
# weaker tenure barrier than before; this REPLACED the uniform barrier that
# throttled renters even for permission-free purchases (mis-specification).
PERMISSION_FREE_TECHS = {'portable_ac'}

# Portable fallback (added 2026-09-02). Previously the permission-blocked
# fixed-install share of a cohort simply could not adopt - i.e. a renter who
# wanted a split AC and was refused bought NOTHING. In reality a blocked
# household can always fall back to a plug-in portable. PORTABLE_FALLBACK_RATE
# = share of blocked fixed-install intenders who settle for a portable
# instead (the rest keep waiting). ASSUMPTION - no source; sensitivity
# parameter. Their purchases are drawn as portables (see the tech draw).
# NOTE: this is a STRUCTURAL fix active in all years -> changes the hindcast
# -> ADOPTION_RATE_SCALE must be re-pinned (calibration round 10).
PORTABLE_FALLBACK_RATE = 0.5

# ---------------------------------------------------------------------------
# POLICY SCENARIOS (added 2026-11-03). All switches default OFF, so the base
# model is byte identical. Policies start in POLICY_START (no hindcast
# effect, no recalibration). POLICY_TRACTS = None -> citywide; a set of
# zsp_ids -> the levers apply only in those tracts (area targeted runs).
POLICY_START = 2026
POLICY_CONSENT_REFORM = False   # tenure barriers move halfway to owner level
CONSENT_REFORM_FRACTION = 0.5   # 0.5 = halfway, 1.0 = full parity
POLICY_SUBSIDY_LOW = 0.0        # CAPEX subsidy share for LOW income (e.g. 0.3)
LAMBDA_RAMP_2050 = None         # e.g. 2.0 -> hazard scale ramps to 2x by 2050
POLICY_TRACTS = None            # None = citywide, else set of zsp_ids


def policy_active(zsp_id, year):
    """True if the policy switches apply to this tract in this year."""
    if year is None or year < POLICY_START:
        return False
    return POLICY_TRACTS is None or zsp_id in POLICY_TRACTS


def _consent_ceiling(ownership, consent, year=None):
    """Decision ceiling, optionally lifted toward the owner level by the
    consent reform (only upward, owner unchanged)."""
    ceil_d = _ramp_val(DECISION_CEILING, THETA_TARGET, year)
    c = ceil_d.get(ownership, 0.5)
    if consent:
        ref = ceil_d['owner']
        if c < ref:
            c = c + CONSENT_REFORM_FRACTION * (ref - c)
    return c


def _consent_ownership_effect(ownership, consent, year=None):
    """PBC ownership effect, optionally lifted toward 1.0 by the reform."""
    e = _ramp_val(OWNERSHIP_EFFECTS, OWNERSHIP_TARGET, year)[ownership]
    if consent and e < 1.0:
        e = e + CONSENT_REFORM_FRACTION * (1.0 - e)
    return e


def hazard_scale(year):
    """Decision hazard scale; under the market maturation scenario it ramps
    linearly from the calibrated value in POLICY_START - 1 to
    LAMBDA_RAMP_2050 x that value in 2050."""
    if LAMBDA_RAMP_2050 is None or year is None or year < POLICY_START:
        return ADOPTION_RATE_SCALE
    f = min(1.0, (year - (POLICY_START - 1)) / (2050 - (POLICY_START - 1)))
    return ADOPTION_RATE_SCALE * (1 + f * (LAMBDA_RAMP_2050 - 1))


def permission_free_share(income, year=None):
    """Share of the income group's tech mix that needs no permission.

    Uses the static 2025 shares unless LOGIT_DRIVES_PERMISSION is on (see
    the cost-responsive shares block) - the permission barrier would then
    tighten as fixed installs get cheaper, which moves adoption, not just
    the technology mix."""
    if year is not None and LOGIT_DRIVES_PERMISSION:
        mix = tech_shares(income, 'SFH', year)
    else:
        mix = TECH_PREFERENCE[income]
    return sum(s for t, s in mix.items() if t in PERMISSION_FREE_TECHS)


def effective_ceiling(income, ownership, consent=False, year=None):
    """Decision ceiling: portable share exempted; blocked fixed-install
    share partially recovered via the portable fallback."""
    p = permission_free_share(income)
    ceil = _consent_ceiling(ownership, consent, year)
    phi = _ramp_val(PORTABLE_FALLBACK_RATE, PHI_TARGET, year)
    return p + (1 - p) * (ceil + (1 - ceil) * phi)


def portable_fallback_weight(income, ownership, consent=False, year=None):
    """Share of a cohort's ADOPTERS who are blocked-fallback buyers
    (forced portable), given the effective ceiling composition."""
    p = permission_free_share(income)
    ceil = _consent_ceiling(ownership, consent, year)
    phi = _ramp_val(PORTABLE_FALLBACK_RATE, PHI_TARGET, year)
    eff = p + (1 - p) * (ceil + (1 - ceil) * phi)
    if eff <= 0:
        return 0.0
    return (1 - p) * (1 - ceil) * phi / eff


def permission_conditional_shares(prefs, ownership, consent=False, year=None):
    """Technology mix among the NON-FORCED adopters of a cohort, i.e. the
    preference mix with every permission-requiring technology weighted by
    the tenure ceiling (fix 2026-10-22, review finding 6).

    The adopter pool is composed of (a) portable-preferrers, who need no
    consent, (b) fixed-install intenders who got landlord consent - a
    DECISION_CEILING fraction of them - and (c) blocked intenders who fall
    back to a portable (drawn separately via portable_fallback_weight).
    Before this fix, group (b) was drawn from the UNCONDITIONAL preference
    mix, silently re-admitting the refused: a mid-income private renter
    ended up with 2.3x the fixed-install share the model's own permission
    accounting allows (37% instead of 16%).

    Works for any prefs dict (SFH 3-tech, MFH 2-tech, logit or table) and
    any ownership (unknown ownership falls back to 0.5 like everywhere
    else). If every option requires permission and the ceiling is 0, the
    draw degenerates to all-portable rather than dividing by zero."""
    ceil = _consent_ceiling(ownership, consent, year)
    cond = {t: (w if t in PERMISSION_FREE_TECHS else w * ceil)
            for t, w in prefs.items()}
    tot = sum(cond.values())
    if tot <= 0:
        return {t: (1.0 if t in PERMISSION_FREE_TECHS else 0.0)
                for t in prefs}
    return {t: w / tot for t, w in cond.items()}


def effective_ownership_effect(income, ownership, consent=False, year=None):
    """PBC ownership effect with the permission-free share exempted."""
    p = permission_free_share(income)
    return p + (1 - p) * _consent_ownership_effect(ownership, consent, year)

# Simulation horizon.
# Starts 2010: the 2010-2025 stretch is a HINDCAST calibrated against observed
# adoption (OBSERVED_ADOPTION below); only years after 2025 are projection.
START_YEAR = 2010
END_YEAR = 2050
SEED_YEAR = START_YEAR

# Converts intention into an annual decision hazard: the share of intenders
# who actually act in a given year. THE main calibration knob (replaces the
# retired exogenous market S-curve). Calibrated against OBSERVED_ADOPTION.
# Calibration log: 0.03 (round 1) -> 0.05 (round 2 trial, overshoots) ->
# 0.035 (round 4 winner with norm-dominant betas + real weather + heat
# memory; anchors within +/-1.4pp) -> 0.021 (round 5, re-pinned after the
# tech-aware tenure barrier weakened renter/social throttles; RMSE 0.90pp)
# -> 0.028 (round 6, re-pinned after COMFORT_SCORES were lowered to
# de-saturate attitude; RMSE 0.76pp) -> 0.024 (round 7b, re-pinned
# for COMFORT_SCORES 0.10/0.30/0.90; RMSE 0.78pp on the BUILDING rate)
# -> 0.026 (round 8: calibration target switched from the building
# rate to dwelling_adoption_rate, because the anchors are household
# (=dwelling) shares; RMSE 0.73pp, residuals +0.3/+0.8/-0.5/-1.1pp at
# 2012/20/22/24; seed re-checked, stays 0.010)
# -> 0.023 (round 10 FINAL: re-pinned after the PORTABLE FALLBACK - a
# structural change active in all years (blocked renters buy portables
# instead of nothing) sped up the hindcast. RMSE 0.80pp, residuals
# +0.5/+1.4/+0.2/-0.5pp at 2012/20/22/24; sweep:
# calibration/calibration_sweep_r10_results.csv)
# -> 0.022 (round 15: re-pinned after the SN SOFT CAP - min(x,1) replaced by
# 1-exp(-x) in get_neighbor_adoption_rate, so SN is lower in the hindcast
# window and the scale rises to compensate. RMSE 0.87pp, residuals
# +0.3/+1.6/+0.2/-0.7pp at 2012/20/22/24; 2050 rate 32.9% (seed 42).
# Sweep 0.020-0.026, minimum interior at 0.022, RMSE rising steeply above;
# partial log: calibration/calibration_sweep_r15_results.csv)
# -> 0.018 (round 23 FINAL: re-pinned after the round 19-22 structural
# changes - literature TPB weights 0.35/0.20/0.45, linear attitude, uncapped
# PBC, linear subjective norm, bound moved to the probability. RMSE 0.89pp,
# residuals +0.32/+1.57/+0.07/-0.77pp at 2012/20/22/24, 2050 rate 29.0%
# (seed 42). Interior minimum, sweep 0.008-0.020:
# calibration/calibration_sweep_r23_results.csv)
ADOPTION_RATE_SCALE = 0.018

# Perception saturation of the subjective norm: when this share of the
# neighbourhood has AC, the norm is perceived as "everyone has one" (SN = 1).
# ASSUMPTION, analogous to critical-mass findings (~25% tips a convention,
# Centola et al. 2018 Science); calibratable. Raw adoption shares (5-15%)
# fed directly into intention made the social term negligible and the
# trajectory linear - this threshold is what lets social feedback compound
# into an S-curve.
# Calibration log: 0.30 (round 2 trial) -> 0.20 (FINAL, round 4 winner)
SN_VISIBILITY_REF = 0.20

# Observed adoption anchors for the hindcast (NOT used by the model - written
# to the yearly output for comparison/calibration only).
# 2012: Stadt Wien Energiebericht via ORF (1.8% of Vienna households).
# 2020/2022/2024: Statistik Austria Mikrozensus "Energieeinsatz der Haushalte"
# (5.3% 2019/20, 7.8% 2021/22, 10.0% 2023/24, AT households; two-year survey
# bins attached to the later year). Units: anchors count households
# (=dwellings); since round 8 the calibration therefore targets
# dwelling_adoption_rate (building rate x dwelling conversion), not the
# building rate.
OBSERVED_ADOPTION = {2012: 0.018, 2020: 0.053, 2022: 0.078, 2024: 0.100}

# Climate parameters
# TEST switch (finding 16): True = saturating attitude bound 1-exp(-1.609x),
# False = the original hard cap min(x, 1.0). See calculate_attitude.
ATTITUDE_SOFT_CAP = True
# Round 19 (2026-11-10): True = attitude is left linear in comfort +
# climate pressure (no cap, no saturation), which is the only form that
# passes the full RCP8.5 vs RCP4.5 difference through to the decision.
# Takes precedence over ATTITUDE_SOFT_CAP. See calculate_attitude.
ATTITUDE_LINEAR = True
# Round 22 (2026-11-10): True = perceived control is left uncapped, so a
# falling price or a subsidy keeps raising it instead of hitting 1.0.
PBC_UNCAPPED = True
# Round 22: True = subjective norm is linear in neighbourhood adoption
# (r / v) instead of saturating, so the neighbour feedback keeps working
# at high adoption. Strengthens the diffusion loop - watch for runaway.
SN_LINEAR = True
BASELINE_HOT_DAYS = 20
CLIMATE_SENSITIVITY = 0.4
# Round 25 (2026-11-11): post-2025 ramp for gamma (regime-dependent parameter).
# None = off. e.g. 0.8 -> gamma rises linearly from CLIMATE_SENSITIVITY in
# 2025 to 0.8 by GAMMA_RAMP_END, then stays there. Hindcast untouched, so
# the calibrated lambda remains valid - no refit needed per scenario.
GAMMA_TARGET = None
GAMMA_RAMP_END = 2040


def gamma_eff(year):
    """Climate sensitivity for a given year under the post-2025 ramp."""
    if GAMMA_TARGET is None or year is None or year <= 2025:
        return CLIMATE_SENSITIVITY
    f = min(1.0, (year - 2025) / (GAMMA_RAMP_END - 2025))
    return CLIMATE_SENSITIVITY + f * (GAMMA_TARGET - CLIMATE_SENSITIVITY)


# Round 26 (2026-11-11): the same post-2025 ramp for the share parameters.
# None = off (baseline values in every year). A target is the FULL value the
# parameter reaches at SHARE_RAMP_END - a dict for the dict parameters, a
# scalar for phi. Hindcast untouched, lambda stays calibrated.
THETA_TARGET = None        # dict like DECISION_CEILING
PHI_TARGET = None          # scalar like PORTABLE_FALLBACK_RATE
INCOME_TARGET = None       # dict like INCOME_SCORES
OWNERSHIP_TARGET = None    # dict like OWNERSHIP_EFFECTS
SHARE_RAMP_END = 2040


def _ramp_val(base, target, year, end=None):
    """Interpolate base -> target between 2025 and end; base before 2026."""
    if target is None or year is None or year <= 2025:
        return base
    f = min(1.0, (year - 2025) / ((end or SHARE_RAMP_END) - 2025))
    if isinstance(base, dict):
        return {k: v + f * (target[k] - v) for k, v in base.items()}
    return base + f * (target - base)
CLIMATE_SCENARIO = 'RCP45'  # 'RCP45' or 'RCP85'

# Citywide mean of HD_Hist_2019 over all tracts (Data/Socio_economic data/
# vienna_zsp_merged.gpkg). Used ONLY to turn the tract value into a ratio.
#
# WHY (fixed 2026-10-13, review finding 1): HD_Hist_2019 is NOT the year 2019.
# Michael Friesenecker's codebook calls it "Average Annual Number of Heat
# Days" - a multi-year average. Proof in the data: HD_Hist_2011 = 23.08 and
# HD_Hist_2019 = 23.18, while the observed Hohe Warte counts for those two
# years were 18 and 38. A cool summer and a hot summer cannot give the same
# number; only an average over many years can.
#
# The old code computed  tract * obs3yr(year) / obs(2019)  - i.e. it divided a
# multi-year AVERAGE (23) by a single hot YEAR (38). That ratio never exceeds
# 1.0 (the highest 3-year mean in the record is 36), so every tract in every
# year was scaled DOWN: 2024 came out at 22 hot days against 45 observed, and
# the whole model operated below the 5RC lookup table's lowest point (29), on
# pure extrapolation. The attitude heat term was clipped to zero for most of
# the calibration window, which left the neighbour term as the only
# time-varying driver - and is why the TPB sweep pushed SN to 0.55.
#
# Now: the tract value supplies only the SPATIAL PATTERN (which tract is
# hotter than the city average, 0.52 to 1.21); the LEVEL comes from observed
# weather in the hindcast and from the 5RC weather series in the projection.
#
# OPEN QUESTION for the data provider: which period does the average cover?
# If it is 1991-2020 the correct divisor is the observed mean over that
# period (about 20 d), not the mean of his own column. That is a ~16%
# difference. Until confirmed, his own column mean is the conservative choice
# because it makes the average tract exactly 1.0.
HD_CITYWIDE_MEAN = 23.18

# Hot days of the 5RC weather series per scenario, counted from
# Climate Data/vienna_hourly_tas.csv (days with Tmax >= 30 C). These are the
# SAME counts that index data/discomfort_5rc.csv, so a projection year built
# from them reads the lookup table at the point 5RC actually simulated.
# The geopackage HD_RCP* columns are deliberately NOT used: they give 22.4 for
# 2030 (below the 2019 value - Vienna cooling for a decade) and 27.2 for 2050,
# which is below the observed 2010-2025 mean of 28.6.
SERIES_HOT_DAYS = {
    'RCP45': {2050: 38, 2080: 43},   # ICHEC_RCP45
    'RCP85': {2050: 53, 2080: 86},   # MOHC_RCP85
}


# Observed hot days (Hitzetage, Tmax >= 30 C) per year, Wien Hohe Warte.
# Source + cross-checks: simulation/data/hot_days_observed_vienna.csv
# (GeoSphere Data Hub klima-v2-1y station 105; Stadt Wien Kenntage table;
# GeoSphere Klimabilanz 2024). Drives the HINDCAST years: the smooth RCP
# interpolation erased the heat spikes (2015: 42, 2019: 38, 2024: 45) that
# reality's adoption boom followed - real weather in, real kink out.
HOT_DAYS_OBSERVED_VIENNA = {
    2010: 15, 2011: 18, 2012: 31, 2013: 26, 2014: 13, 2015: 42,
    2016: 20, 2017: 38, 2018: 37, 2019: 38, 2020: 21, 2021: 24,
    2022: 31, 2023: 32, 2024: 45, 2025: 27,
}
OBSERVED_LAST_YEAR = max(HOT_DAYS_OBSERVED_VIENNA)

# Attitude reacts to the mean of the last N observed summers (heat memory),
# not only the current one. ASSUMPTION (behavioural lag); calibratable.
# Round 18 (2026-11-10): 3 -> 1. The three year mean smeared the observed
# summers so that heat pressure FELL from 0.60 (2020) to 0.27 (2022) while
# observed adoption made its steepest jump, 5.3 -> 7.8 percent. Attitude was
# therefore anti correlated with the data in the decisive years, which is why
# a free beta fit drives the attitude weight to zero. With a one year memory
# the decision follows the summer the household actually just lived through.
HEAT_MEMORY_YEARS = 1


def get_hot_days(hot_days_proj, year):
    """Hot days for a given year, per tract.

    SPATIAL PATTERN from the tract (HD_Hist_2019 relative to the citywide
    mean, 0.52 to 1.21); LEVEL from weather:

      hindcast   : mean of the last HEAT_MEMORY_YEARS observed summers
                   (Hohe Warte, data/hot_days_observed_vienna.csv)
      projection : straight line from the last observed level to the 5RC
                   weather series value for the active scenario
                   (SERIES_HOT_DAYS; 38 d for RCP4.5 2050, 53 d for RCP8.5)

    The tract value is a multi-year average and is therefore used only as a
    ratio - see HD_CITYWIDE_MEAN for the full reasoning and for why the
    geopackage HD_RCP* columns are not used."""
    # Spatial pattern from the tract, level from real/simulated weather.
    # The tract value is a multi-year average, so it is used ONLY as a ratio
    # against the citywide mean - see HD_CITYWIDE_MEAN for why.
    ratio = hot_days_proj['RCP45'][2019] / HD_CITYWIDE_MEAN

    if year <= OBSERVED_LAST_YEAR:
        # Heat memory: attitude follows the mean of the last HEAT_MEMORY_YEARS
        # observed summers, not only the current one (people buy because of
        # the summers they lived through - the 2017-19 heat block drove the
        # 2020-21 purchases). Years before the series start fall back to the
        # first observed year.
        return ratio * _observed_level(year)

    # Projection: straight line from the last observed level to the 5RC
    # series value for the active scenario.
    last = _observed_level(OBSERVED_LAST_YEAR)
    anchors = SERIES_HOT_DAYS[CLIMATE_SCENARIO]
    if year <= 2050:
        level = last + (anchors[2050] - last) * (year - OBSERVED_LAST_YEAR)                 / (2050 - OBSERVED_LAST_YEAR)
    else:
        level = anchors[2050] + (anchors[2080] - anchors[2050])                 * (year - 2050) / 30
    return ratio * level


def _observed_level(year):
    """Citywide hot-day level: mean of the last HEAT_MEMORY_YEARS observed
    summers (Hohe Warte, data/hot_days_observed_vienna.csv)."""
    first = min(HOT_DAYS_OBSERVED_VIENNA)
    window = [HOT_DAYS_OBSERVED_VIENNA[max(first, min(year, OBSERVED_LAST_YEAR) - k)]
              for k in range(HEAT_MEMORY_YEARS)]
    return sum(window) / len(window)

# RETIRED 2026-08-19 (exogenous market S-curve, removed): diffusion now
# emerges endogenously from TPB + subjective norm; intention is converted to
# an annual hazard via ADOPTION_RATE_SCALE. Kept for the paper's
# before/after comparison. NOTE: with the multiplier gone, 'archetype' no
# longer affects dynamics - it remains a reporting split only.
DIFFUSION_MULTIPLIERS = {
    'SFH_pre1980': 0.6,
    'SFH_1980_2000': 1.0,
    'SFH_post2000': 1.4,
    'MFH_pre1980': 0.6,
    'MFH_1980_2000': 1.0,
    'MFH_post2000': 1.0,
}

# Technology lifetime
TECH_LIFETIME = {
    'portable_ac': 10,
    'split_ac': 15,
    'heat_pump': 20,
    # Building-scale central cooling (in Austrian MFH new builds typically a
    # reversible A2W/ground-source heat pump with concrete core activation /
    # fan coils; can also be a chiller or district cooling - hence the
    # generic name). Lifetime 20y (VDI 2067 range for central plants).
    # Enters ONLY via the pre-installed new-build channel (developer
    # decision) - never via the household tech draw; renewed like-for-like
    # at end of life (building-plant maintenance, landlord decision).
    'central_cooling': 20,
}

# Technology preference by income
TECH_PREFERENCE = {
    'high': {'heat_pump': 0.40, 'split_ac': 0.35, 'portable_ac': 0.25},
    'mid': {'split_ac': 0.35, 'portable_ac': 0.55, 'heat_pump': 0.10},
    'low': {'portable_ac': 0.90, 'split_ac': 0.10, 'heat_pump': 0.0},
}

# Building-type availability (added 2026-09-03): 'heat_pump' = reversible
# air-to-water HP cooling the dwelling via its hydronic circuit - standard
# in SFH, NOT available per-flat in MFH (the hydronic HP route in an MFH is
# the BUILDING-scale plant, see central_cooling / queue C). MFH households
# therefore cannot draw heat_pump; its share folds into split_ac (nearest
# fixed-install alternative). The portable share is untouched, so the
# permission/ceiling logic (permission_free_share) stays btype-independent;
# price_index also stays on the income-level mix (perception index -
# documented simplification).
_MFH_PREFERENCE = {
    inc: {'heat_pump': 0.0,
          'split_ac': p['split_ac'] + p['heat_pump'],
          'portable_ac': p['portable_ac']}
    for inc, p in TECH_PREFERENCE.items()
}


def tech_preference(income, btype):
    """Income tech mix, restricted by building type (no per-flat HP in MFH)."""
    return TECH_PREFERENCE[income] if btype == 'SFH' else _MFH_PREFERENCE[income]

# ---------------------------------------------------------------------------
# Falling equipment prices -> PBC ("Option A", added 2026-08-20)
#
# Post-2025 the cost barrier eases as equipment CAPEX falls. Trajectories are
# the endogenous-learning output of the optimization model
# (optimization/output/2026-08-07_1655_learning/capex_trajectory.csv),
# treated here as an EXOGENOUS world-market price path (Vienna's adoption does
# not move global AC prices; one-way coupling, shared by both models so the
# optimization-vs-simulation gap isolates decision behaviour).
# EUR per unit, 5-year steps, linearly interpolated in between.
CAPEX_TRAJECTORY = {
    'split_ac':    {2025: 1700, 2030: 1677, 2035: 1675, 2040: 1529, 2045: 1419, 2050: 1347},
    'portable_ac': {2025: 600,  2030: 593,  2035: 584,  2040: 568,  2045: 550,  2050: 533},
    'heat_pump':   {2025: 4400, 2030: 2722, 2035: 2227, 2040: 2018, 2045: 1818, 2050: 1684},
}

# The optimizer's heat-pump decline (-3.8%/yr) is a known artifact of the
# 5,000-unit cumulative-production baseline in learning_curve.py (documented
# in jrc-cooling/docs/task3_assumptions_log.md, P2b action item). Until that
# is fixed, cap the HP price decline at the literature value of -2%/yr
# (Weiss et al. learning rate, annualized - see the same log, entry #1).
HP_MAX_ANNUAL_DECLINE = 0.02

# How strongly a price drop raises PBC: multiplier 1 + s*(1 - price_index).
# s = 1.0 means a 20% cheaper device lifts the cost-barrier term by 20%
# (unit elasticity, neutral default). ASSUMPTION - no Vienna estimate exists;
# vary in sensitivity runs.
PRICE_SENSITIVITY = 1.0

# First year prices act. Everything <= 2025 sees index 1.0, so the calibrated
# hindcast (2010-2024) is bit-identical with or without this mechanism.
PRICE_START_YEAR = 2026

_PRICE_INDEX_CACHE = {}


def price_index(income, year):
    """Income-group equipment price index, 2025 = 1.0.

    Each income group sees the price path of the technology mix it actually
    buys (TECH_PREFERENCE weights): low income mostly the portable path,
    high income mostly heat pump/split. Flat beyond 2050."""
    if year < PRICE_START_YEAR:
        return 1.0
    key = (income, min(year, 2050))
    if key not in _PRICE_INDEX_CACHE:
        y = key[1]
        idx = 0.0
        for tech, share in TECH_PREFERENCE[income].items():
            if share == 0:
                continue
            traj = CAPEX_TRAJECTORY[tech]
            yrs = sorted(traj)
            rel = np.interp(y, yrs, [traj[k] / traj[2025] for k in yrs])
            if tech == 'heat_pump':
                rel = max(rel, (1 - HP_MAX_ANNUAL_DECLINE) ** (y - 2025))
            idx += share * rel
        _PRICE_INDEX_CACHE[key] = idx
    return _PRICE_INDEX_CACHE[key]

# ---------------------------------------------------------------------------
# Cost-responsive technology shares ("Option B", added 2026-10-12)
#
# Replaces the FROZEN TECH_PREFERENCE shares in the technology draw with a
# multinomial logit over the ANNUALISED COST of each technology:
#
#     C_t(year) = CAPEX_t(year) / lifetime_t
#                 + cooling_kWh / efficiency_t * electricity_price
#
#     share_t  = exp(alpha_t - BETA * C_t) / sum_j exp(alpha_j - BETA * C_j)
#
# alpha_t is an income-specific constant absorbing everything that is NOT
# cost - no installation, no landlord, buy it in a shop today. It is SOLVED
# (not assumed) so that the year-2025 shares reproduce TECH_PREFERENCE
# exactly:   alpha_t = ln(share_t^2025) + BETA * C_t(2025).
# Prices are flat up to PRICE_START_YEAR, so every year <= 2025 returns the
# TECH_PREFERENCE shares bit-for-bit and the calibrated hindcast is
# unchanged. Only the post-2025 trajectory is new.
#
# This is what makes price-based policy possible: a purchase subsidy lowers
# CAPEX_t, which moves the shares. With the frozen table it could not.
#
# NOTE this is the DECISION RULE only. The tenure permission barrier
# (effective_ceiling / portable_fallback_weight) still sits on top unchanged:
# income decides what a household prefers, tenure decides what it may install.
LOGIT_TECHS = ('portable_ac', 'split_ac', 'heat_pump')

# Service life used to annualise CAPEX: the SAME dict that governs equipment
# turnover (TECH_LIFETIME above), which also matches the optimization's
# TECHNOLOGIES lifetimes (10 / 15 / 20).
#
# BUG FIXED 2026-10-13 (review finding 2): the Option B commit e7afc33
# redefined TECH_LIFETIME here as {portable 8, split 15, heat_pump 18}. Being
# later in the file it SHADOWED the real dict, so check_expirations silently
# used 8 and 18 instead of 10 and 20, and central_cooling - absent from the
# duplicate - fell through to the .get(tech, 10) default instead of its
# documented 20 years. Equipment turnover was therefore wrong in every year
# including the hindcast: central plants renewed twice as often as intended,
# and the 2005 seed portables expired in 2013, inside the calibration window
# that apply_initial_stock was explicitly designed to keep clear of.

# Seasonal efficiency (kWh cooling per kWh electricity). Portable is a
# single-duct unit - the exhaust pulls warm outside air back in, hence the
# low effective figure. Same values the optimization uses.
TECH_EFFICIENCY = {'portable_ac': 2.5, 'split_ac': 4.0, 'heat_pump': 5.0}

# EUR/kWh. FLAT, and deliberately the same constant the optimization uses
# (run_with_learning.py: elec_price=0.25) so the optimization-vs-simulation
# gap stays a pure difference in decision rule, not in price assumptions.
# A price path must therefore be introduced in BOTH models or neither.
ELECTRICITY_PRICE = 0.25

# Representative annual cooling demand per dwelling (kWh). Only the RELATIVE
# cost ordering matters here, so a single representative figure is used
# rather than the per-archetype 5RC series. ASSUMPTION - sensitivity param.
COOLING_KWH_PER_DWELLING = 500.0

# Cost sensitivity. 0 = cost ignored (shares stay at their 2025 values for
# ever, i.e. the old frozen table); large = everyone buys the cheapest.
# ASSUMPTION - no Austrian discrete-choice estimate exists. Vary it with
# calibration/sweep_logit_beta.py and report a range, not a point.
LOGIT_BETA = 0.02

# TECH_PREFERENCE gives low income a heat-pump share of exactly 0, and
# ln(0) is -inf - the technology could then never be bought at any price.
# Give it a small floor so price movements can bring it in.
LOGIT_SHARE_FLOOR = 0.005

# Should the price-responsive shares also feed permission_free_share()?
# That function decides how much of a cohort needs no landlord consent, so
# letting it move means cheaper fixed installs -> fewer permission-free
# portables -> slightly LOWER adoption. Arguably correct, but it changes
# adoption as well as the technology mix, so it is off by default and the
# permission logic keeps its static 2025 shares.
LOGIT_DRIVES_PERMISSION = False

_ALPHA_CACHE = {}
_SHARE_CACHE = {}


def _capex(tech, year):
    """Equipment CAPEX in EUR, interpolated, flat before 2025 and after 2050."""
    traj = CAPEX_TRAJECTORY[tech]
    yrs = sorted(traj)
    y = min(max(year, yrs[0]), yrs[-1])
    val = float(np.interp(y, yrs, [traj[k] for k in yrs]))
    if tech == 'heat_pump':
        # same cap as price_index: the optimizer's -3.8%/yr HP decline is a
        # known artifact; hold it to the literature value of -2%/yr.
        floor = traj[2025] * (1 - HP_MAX_ANNUAL_DECLINE) ** max(y - 2025, 0)
        val = max(val, floor)
    return val


def annualised_cost(tech, year):
    """EUR per year of owning and running `tech`: capital + electricity."""
    return (_capex(tech, year) / TECH_LIFETIME[tech]
            + COOLING_KWH_PER_DWELLING / TECH_EFFICIENCY[tech]
            * ELECTRICITY_PRICE)


def _alpha(income):
    """Non-cost constants, solved so that 2025 reproduces TECH_PREFERENCE."""
    key = (income, LOGIT_BETA)
    if key not in _ALPHA_CACHE:
        base = TECH_PREFERENCE[income]
        raw = {t: max(base.get(t, 0.0), LOGIT_SHARE_FLOOR) for t in LOGIT_TECHS}
        tot = sum(raw.values())
        _ALPHA_CACHE[key] = {
            t: math.log(raw[t] / tot) + LOGIT_BETA * annualised_cost(t, 2025)
            for t in LOGIT_TECHS
        }
    return _ALPHA_CACHE[key]


def tech_shares(income, btype, year, subsidy=0.0):
    """Cost-responsive technology shares, MFH-restricted.

    year <= PRICE_START_YEAR - 1 returns the TECH_PREFERENCE shares exactly
    (prices are flat there), so the calibrated hindcast is untouched.
    A policy subsidy reduces the capital part of the annualised cost.
    """
    yr = max(min(year, 2050), 2025) if year >= PRICE_START_YEAR else 2025
    key = (income, btype, yr, LOGIT_BETA, round(subsidy, 3))
    if key not in _SHARE_CACHE:
        a = _alpha(income)
        u = {t: a[t] - LOGIT_BETA * (annualised_cost(t, yr)
             - (0.0 if t in PERMISSION_FREE_TECHS else subsidy)
             * _capex(t, yr) / TECH_LIFETIME[t])
             for t in LOGIT_TECHS}
        hi = max(u.values())                      # subtract max: no overflow
        e = {t: math.exp(v - hi) for t, v in u.items()}
        tot = sum(e.values())
        sh = {t: e[t] / tot for t in LOGIT_TECHS}
        if btype != 'SFH':
            # no per-flat air-to-water HP in an MFH; fold into split_ac
            sh = {'heat_pump': 0.0,
                  'split_ac': sh['split_ac'] + sh['heat_pump'],
                  'portable_ac': sh['portable_ac']}
        _SHARE_CACHE[key] = sh
    return _SHARE_CACHE[key]


# Per-tract building counts from the spatial preprocessing pipeline
# (Geodaten/prepare_building_stock.py: MA20 footprints x Realnutzung x tracts)
BUILDING_COUNTS_CSV = Path(__file__).parent.parent / 'Geodaten' / 'processed_files' / 'tract_model_input.csv'

# Dwellings per building, per (tract x building type), from
# Geodaten/prepare_dwelling_factors.py: MA20 heated floor area allocated to
# dwellings, calibrated per district to the official Registerzaehlung 2021
# dwelling stock (Vienna 1,074,967; source in that script's header).
# REPORTING ONLY - converts building-level results to dwelling-level
# (adopted_dwellings = adopted_buildings x dw_per_building; assumes the
# building-level adoption rate applies uniformly to the dwellings of a
# tract x type segment, consistent with the household-based calibration
# anchors). No effect on adoption dynamics.
DWELLING_FACTORS_CSV = Path(__file__).parent.parent / 'Geodaten' / 'processed_files' / 'dwelling_factors.csv'

# ---------------------------------------------------------------------------
# MA37 register data (added 2026-09-08). CONFIDENTIAL source files
# (Data/MA37/, gitignored); derived tables produced by the Stage-1
# integration (see STATUS.md). When USE_MA37 is on and the files exist:
# - dwelling factors: the BGF-estimated per-tract factors are RESCALED so
#   each tract's dwelling total matches the register's real "aktive
#   Wohnungen" count (citywide 1.092M, +1.6% vs Registerzaehlung; 17 tiny
#   tracts guard-capped at ratio 0.2-5; 1 unmatched tract keeps estimate)
# - age shares: per-tract construction-period shares (100% register
#   coverage) replace the district marginals DISTRICT_AGE_SHARES; per
#   tract x SFH-proxy/MFH (register logic: <=2 dwellings = SFH-like;
#   MFH_small/MFH_large share one tract split). District table stays as
#   fallback for tracts missing from the file.
USE_MA37 = True
MA37_DWELLING_FACTORS = Path(__file__).parent.parent / 'Data' / 'MA37' / 'derived_dwelling_factors.csv'
MA37_AGE_SHARES = Path(__file__).parent.parent / 'Data' / 'MA37' / 'derived_age_shares_tract.csv'


def load_dwelling_factors():
    """(ZGEB_ID str, btype) -> dwellings per building; plus citywide
    per-type means as fallback for tracts missing from the factor file.
    Prefers the MA37-rescaled table when enabled and present."""
    path = DWELLING_FACTORS_CSV
    if USE_MA37 and MA37_DWELLING_FACTORS.exists():
        path = MA37_DWELLING_FACTORS
        print("Dwelling factors: MA37-rescaled (register 'aktive Wohnungen')")
    df = pd.read_csv(path, dtype={'ZGEB_ID': str})
    factors = {(r['ZGEB_ID'], r['btype']): float(r['dw_per_building'])
               for _, r in df.iterrows()}
    by_type = df.groupby('btype').agg(dw=('dwellings', 'sum'),
                                      n=('n_buildings', 'sum'))
    fallback = (by_type['dw'] / by_type['n']).to_dict()
    return factors, fallback


def load_ma37_age_shares():
    """(ZGEB_ID str, 'SFH'|'MFH') -> {age_class: share}; {} if disabled
    or the confidential-derivative file is absent."""
    if not (USE_MA37 and MA37_AGE_SHARES.exists()):
        return {}
    df = pd.read_csv(MA37_AGE_SHARES, dtype={'ZGEB_ID': str})
    shares = {}
    for _, r in df.iterrows():
        shares[(r['ZGEB_ID'], r['btype2'])] = {
            'pre1981': float(r['pre1981']),
            '1981_2000': float(r['1981_2000']),
            'post2000': float(r['post2000']),
        }
    if shares:
        print(f"Age shares: MA37 per-tract ({len(shares)} tract x type rows; "
              f"district marginals as fallback)")
    return shares

# Construction-age shares per district, aggregated to pre-1981 / 1981-2000 /
# post-2000 (DATA - replaces the earlier citywide assumption).
# Source: Statistik Austria, register-based Gebaeude- und Wohnungszaehlung,
#   "Gebaeude nach ueberwiegender Gebaeudeeigenschaft, Eigentumsverhaeltnis,
#   Errichtungsjahr und Politischem Bezirk", edition 2024.
#   https://www.statistik.at/fileadmin/pages/354/Ergebnisse_im_Ueberblick_Gebaeude_ab_2021.ods
# Limitation: age distribution of ALL buildings per district (marginal) -
# within a district the same split applies to every building type.
DISTRICT_AGE_SHARES = {
    1:  {'pre1981': 0.916, '1981_2000': 0.051, 'post2000': 0.033},
    2:  {'pre1981': 0.607, '1981_2000': 0.149, 'post2000': 0.244},
    3:  {'pre1981': 0.793, '1981_2000': 0.093, 'post2000': 0.115},
    4:  {'pre1981': 0.902, '1981_2000': 0.050, 'post2000': 0.048},
    5:  {'pre1981': 0.874, '1981_2000': 0.070, 'post2000': 0.056},
    6:  {'pre1981': 0.841, '1981_2000': 0.104, 'post2000': 0.056},
    7:  {'pre1981': 0.845, '1981_2000': 0.080, 'post2000': 0.076},
    8:  {'pre1981': 0.913, '1981_2000': 0.056, 'post2000': 0.031},
    9:  {'pre1981': 0.882, '1981_2000': 0.068, 'post2000': 0.050},
    10: {'pre1981': 0.620, '1981_2000': 0.193, 'post2000': 0.187},
    11: {'pre1981': 0.552, '1981_2000': 0.230, 'post2000': 0.219},
    12: {'pre1981': 0.748, '1981_2000': 0.107, 'post2000': 0.145},
    13: {'pre1981': 0.737, '1981_2000': 0.130, 'post2000': 0.133},
    14: {'pre1981': 0.649, '1981_2000': 0.155, 'post2000': 0.196},
    15: {'pre1981': 0.807, '1981_2000': 0.099, 'post2000': 0.094},
    16: {'pre1981': 0.732, '1981_2000': 0.126, 'post2000': 0.142},
    17: {'pre1981': 0.665, '1981_2000': 0.164, 'post2000': 0.171},
    18: {'pre1981': 0.794, '1981_2000': 0.097, 'post2000': 0.109},
    19: {'pre1981': 0.693, '1981_2000': 0.149, 'post2000': 0.158},
    20: {'pre1981': 0.815, '1981_2000': 0.096, 'post2000': 0.089},
    21: {'pre1981': 0.481, '1981_2000': 0.225, 'post2000': 0.293},
    22: {'pre1981': 0.393, '1981_2000': 0.283, 'post2000': 0.325},
    23: {'pre1981': 0.537, '1981_2000': 0.254, 'post2000': 0.208},
}

# Citywide fallback for a district missing above (Vienna 2024 official shares)
VIENNA_AGE_SHARES = {'pre1981': 0.604, '1981_2000': 0.188, 'post2000': 0.208}

# Age class -> archetype name, per building type
AGE_TO_ARCHETYPE = {
    'SFH':       {'pre1981': 'SFH_pre1980', '1981_2000': 'SFH_1980_2000', 'post2000': 'SFH_post2000'},
    'MFH_small': {'pre1981': 'MFH_pre1980', '1981_2000': 'MFH_1980_2000', 'post2000': 'MFH_post2000'},
    'MFH_large': {'pre1981': 'MFH_pre1980', '1981_2000': 'MFH_1980_2000', 'post2000': 'MFH_post2000'},
}

# Ownership distribution by building type AND income
# High income → more likely owner; Low income → more likely social housing
# MFH rows recalibrated 2026-08-24 so the citywide DWELLING shares match the
# official Vienna tenure distribution (Statistik Austria, Mikrozensus Wohnen
# 2024, Grafik 3.3 p.25, line-verified: Hauseigentum 5% + Wohnungseigentum
# 14% -> owner ~20%; andere Hauptmiete 34% -> private ~36%; Gemeinde 21% +
# Genossenschaft 20% -> social/cooperative ~44%; "Sonstige" 4% dropped and
# renormalized). Model implies 19.6/36.5/43.9 (old table: 10.6/36.5/52.9 -
# it had no Wohnungseigentum/condo channel in MFH). Rows include a small
# upward compensation on MFH owner because tiny owner fractions round to
# zero in small tract cells (largest-remainder rounding loses ~1.4pp owner).
# The income-conditional split WITHIN these anchored marginals remains an
# ASSUMPTION (condos skew high income); MFH_small and MFH_large share one
# row (no data to split them).
OWNERSHIP_BY_INCOME = {
    'MFH': {
        'high': {'owner': 0.42, 'private_renter': 0.44, 'social_housing': 0.14},
        'mid':  {'owner': 0.19, 'private_renter': 0.40, 'social_housing': 0.41},
        'low':  {'owner': 0.04, 'private_renter': 0.31, 'social_housing': 0.65},
    },
    'SFH': {
        'high': {'owner': 0.80, 'private_renter': 0.15, 'social_housing': 0.05},
        'mid':  {'owner': 0.60, 'private_renter': 0.25, 'social_housing': 0.15},
        'low':  {'owner': 0.40, 'private_renter': 0.35, 'social_housing': 0.25},
    }
}

# ---------------------------------------------------------------------------
# Real per-tract tenure (integrated 2026-10-23). Source: MA23 dwelling
# register 2021 via Data/Socio_economic data/140926/
# Data_4_aadit_Housing_140926.xlsx (confidential folder, gitignored - read at
# runtime, documented fallback below). Replaces the citywide-only application
# of OWNERSHIP_BY_INCOME: previously every tract carried the same tenure mix;
# the register shows social housing spanning 0-99% across tracts.
#
# Category mapping (register -> model classes):
#   owner          = OWNH (house owner-occupied) + OWND (condominium)
#   private_renter = PRIV_RENT (free-market and rent-regulated)
#   social_housing = GEM_RENT (Gemeindebau) + LPHA_RENT (limited-profit)
#   OTH_LEG (other legal relationship, e.g. service dwellings/sublets,
#   20.7% citywide) is allocated PROPORTIONALLY across the three classes
#   within each tract - ASSUMPTION, definition query to the data provider
#   still open.
#
# The income-conditional structure of OWNERSHIP_BY_INCOME is KEPT: per tract,
# each income row of the table is rescaled (iterative proportional fitting
# over the tract's income mix) so that the tract's aggregate tenure equals
# the register values. Poor->social within a tract survives; the tract
# totals are data. Tracts missing from the register (17 empty + unmatched)
# fall back to the citywide table unchanged.
USE_REAL_TENURE = True
_TENURE_XLSX = (Path(__file__).parent.parent / 'Data' / 'Socio_economic data'
                / '140926' / 'Data_4_aadit_Housing_140926.xlsx')
_REAL_TENURE = None


def _load_real_tenure():
    """{tract id: {'owner','private_renter','social_housing'}} shares."""
    global _REAL_TENURE
    if _REAL_TENURE is None:
        _REAL_TENURE = {}
        if USE_REAL_TENURE and _TENURE_XLSX.exists():
            df = pd.read_excel(_TENURE_XLSX, usecols=[
                'id', 'pDWE_OWNH_21', 'pDWE_OWND_21', 'pDWE_PRIV_RENT_21',
                'pDWE_GEM_RENT_21', 'pDWE_LPHA_RENT_21', 'pDWE_OTH_LEG'])
            for r in df.itertuples(index=False):
                own = r.pDWE_OWNH_21 + r.pDWE_OWND_21
                priv = r.pDWE_PRIV_RENT_21
                soc = r.pDWE_GEM_RENT_21 + r.pDWE_LPHA_RENT_21
                core = own + priv + soc           # OTH_LEG spread pro rata
                if core > 1.0:                    # skip empty tracts
                    _REAL_TENURE[int(r.id)] = {
                        'owner': own / core,
                        'private_renter': priv / core,
                        'social_housing': soc / core}
            print(f"Tenure: real per-tract register data for "
                  f"{len(_REAL_TENURE)} tracts (MA23 2021, OTH_LEG pro rata)")
        else:
            print("Tenure: citywide OWNERSHIP_BY_INCOME FALLBACK (real data "
                  "off or file missing)")
    return _REAL_TENURE


def tract_ownership_table(zsp_id, income_dist):
    """OWNERSHIP_BY_INCOME rescaled so this tract's aggregate tenure matches
    the register. IPF over {income rows} x {tenure cols}: start from the
    citywide income-conditional table weighted by the tract's income mix,
    scale columns to the register targets, renormalise rows, repeat.
    Returns {bldg_type: {income: {tenure: share}}}; falls back to the
    citywide table when the tract is not in the register."""
    target = _load_real_tenure().get(int(zsp_id))
    if target is None:
        return OWNERSHIP_BY_INCOME
    out = {}
    tenures = ('owner', 'private_renter', 'social_housing')
    for btype, table in OWNERSHIP_BY_INCOME.items():
        # seed: joint distribution income x tenure under the citywide table
        joint = {inc: {t: income_dist.get(inc, 0.0) * table[inc][t]
                       for t in tenures} for inc in table}
        for _ in range(50):
            # column step: match the tract's tenure totals
            col = {t: sum(joint[i][t] for i in joint) for t in tenures}
            for t in tenures:
                f = (target[t] / col[t]) if col[t] > 0 else 0.0
                for i in joint:
                    joint[i][t] *= f
            # row step: keep the tract's income mix
            done = True
            for i in joint:
                row = sum(joint[i].values())
                want = income_dist.get(i, 0.0)
                if row > 0:
                    f = want / row
                    if abs(f - 1.0) > 1e-9:
                        done = False
                    for t in tenures:
                        joint[i][t] *= f
            if done:
                break
        out[btype] = {}
        for i in joint:
            row = sum(joint[i].values())
            out[btype][i] = ({t: joint[i][t] / row for t in tenures}
                             if row > 0 else dict(OWNERSHIP_BY_INCOME[btype][i]))
    return out


# Comfort need distribution
COMFORT_DISTRIBUTION = {'low': 0.20, 'mid': 0.40, 'high': 0.40}

# ---------------------------------------------------------------------------
# New construction (added 2026-09-02). The stock was frozen at the 2019
# inventory; in reality Vienna adds ~10k new dwellings/yr, increasingly with
# cooling pre-installed - a growing cooled-stock component the model missed.
# Mechanism: from NEW_BUILD_START on, each year's completions are added to
# dedicated new-build cohorts (newest MFH archetype); a year-dependent share
# arrives already cooled (adopted at entry, tech from PREINSTALLED_TECH,
# enters the normal replacement cycle). The rest join the non-adopter pool.
# Starting at 2025 keeps the calibrated 2010-2024 hindcast bit-identical
# (no cohort has stock before then, no RNG draw happens before then).
NEW_CONSTRUCTION = True
NEW_BUILD_START = 2025

# DATA (2026-09-02, replaces the flat 10k placeholder): net new dwellings
# per year, derived from the Invert/EE-Lab COIN run - scenario
# aut_coin_ICHEC_45_high_WAM_21_55_ab (RCP4.5, matches CLIMATE_SCENARIO),
# file 001_bca_nd_number_of_dwellings_sh.csv (residential categories
# SFHdh/SFHsdh/MFH_1/MFH_2), M:\projects\2025_COIN\invert\output\
# output_2026_06_06_V1. Austria's NET residential dwelling growth
# (0.88%/yr 2023 declining to 0.68%/yr 2050, annually interpolated) applied
# to the Vienna model stock (1,052,136 dwellings): ~9.1k/yr -> ~8.5k/yr,
# total +229k by 2050. ASSUMPTION within the data: Vienna grows at the
# national rate (conservative - Vienna historically grows faster);
# net growth, so demolition is implicitly included.
NEW_DWELLINGS_PER_YEAR = {
    2025: 9078, 2026: 9049, 2027: 9049, 2028: 8965, 2029: 8965,
    2030: 8965, 2031: 8899, 2032: 8899, 2033: 8879, 2034: 8886,
    2035: 8886, 2036: 8888, 2037: 8888, 2038: 8888, 2039: 8888,
    2040: 8888, 2041: 8790, 2042: 8790, 2043: 8790, 2044: 8790,
    2045: 8790, 2046: 8452, 2047: 8452, 2048: 8452, 2049: 8452,
    2050: 8452,
}

# New builds are treated as large MFH. ASSUMPTION: ~60 dwellings per new
# building (large multi-storey projects dominate Vienna completions).
NEW_BUILD_DW_PER_BLDG = 60

# Share of new dwellings completed with cooling already installed, linear
# ramp NEW_BUILD_START -> 2050. ASSUMPTION - no official statistic exists;
# scenario parameter, vary in sensitivity runs.
PREINSTALLED_SHARE_START = 0.20
PREINSTALLED_SHARE_2050 = 0.50

# Pre-installed systems are fixed installations chosen by the developer -
# never portables. Central cooling (building-scale plant) is the standard
# in larger Vienna new builds (e.g. Seestadt: central reversible HP +
# concrete core activation). Shares ASSUMPTION - replace with developer/
# Wohnbaufoerderung statistics when available.
# (per-flat heat_pump removed 2026-09-03 - new builds are MFH, where the
# hydronic HP route IS the central plant; its share folded into central)
PREINSTALLED_TECH = {'central_cooling': 0.70, 'split_ac': 0.30}

# Tenure mix of new construction (subsidized/cooperative-heavy in Vienna).
# ASSUMPTION - replace with Wohnbaufoerderung statistics when available.
NEW_BUILD_OWNERSHIP = {'owner': 0.25, 'private_renter': 0.30,
                       'social_housing': 0.45}

# Where new construction happens: district shares of residential buildings
# erected 2011 or later (DATA - Statistik Austria register GWZ, edition 2024,
# same ODS as DISTRICT_AGE_SHARES: Geodaten/Ergebnisse_im_Ueberblick_
# Gebaeude_ab_2021.ods, column "2011 und spaeter", Vienna districts,
# extracted 2026-09-02). Cross-checked against register growth 2021->2024
# per district (same table, sheets 2021/2024): both put ~57% of new
# construction in districts 21+22+23. Within a district, allocation stays
# proportional to existing MFH stock x tract income mix x tenure mix.
NEW_BUILD_DISTRICT_SHARES = {
    1: 0.001, 2: 0.035, 3: 0.013, 4: 0.002, 5: 0.002, 6: 0.002,
    7: 0.002, 8: 0.000, 9: 0.002, 10: 0.068, 11: 0.039, 12: 0.031,
    13: 0.038, 14: 0.068, 15: 0.010, 16: 0.027, 17: 0.029, 18: 0.014,
    19: 0.044, 20: 0.005, 21: 0.170, 22: 0.293, 23: 0.103,
}


# ---------------------------------------------------------------------------
# Income growth / migration (added 2026-09-02). The income mix was frozen at
# 2019; SSP2 projects Vienna's low-income share falling ~40% -> ~30% by 2050
# (per tract, pN_NetIncLow_*_SSP2 in the socio-economic geopackage). Each
# year from INCOME_MIGRATION_START, non-adopted buildings are relabelled
# from 'low' to 'mid'/'high' (60/40, the creation-time split of non-low)
# within the SAME tract x archetype x tenure, until the tract's low share
# matches the interpolated SSP2 target. Cohort structure untouched - only
# counts move between already-existing cohorts; adopted buildings never
# migrate (ledger stays intact). Self-correcting level comparison (no drift
# accumulator needed: an un-movable fraction this year raises next year's
# gap). Starting 2026 keeps the hindcast bit-identical.
INCOME_MIGRATION = True
INCOME_MIGRATION_START = 2026
MIGRATE_HIGH_SHARE = 0.40  # migrants go 60% mid / 40% high (creation rule)


def target_low_share(pct_low_income_proj, year):
    """Interpolated SSP2 low-income share (0-1) for a tract-year."""
    a = pct_low_income_proj
    if year <= 2019:
        return a[2019] / 100
    if year >= 2050:
        return a[2050] / 100
    lo = max(y for y in a if y <= year)
    hi = min(y for y in a if y >= year)
    if hi == lo:
        return a[lo] / 100
    return (a[lo] + (a[hi] - a[lo]) * (year - lo) / (hi - lo)) / 100


def _move_one_ledger_unit(src, dst, rng_draw):
    """Move one adopted unit's ledger entry (install year + tech, drawn
    proportionally to the source cohort's ledger) from src to dst."""
    entries = [(y, t, n) for y, techs in src['adoptions_by_year'].items()
               for t, n in techs.items() if n > 0]
    total = sum(n for _, _, n in entries)
    if total <= 0:
        return
    pick = rng_draw * total
    for y, t, n in entries:
        pick -= n
        if pick < 0:
            src['adoptions_by_year'][y][t] -= 1
            if src['adoptions_by_year'][y][t] == 0:
                del src['adoptions_by_year'][y][t]
                if not src['adoptions_by_year'][y]:
                    del src['adoptions_by_year'][y]
            dst['adoptions_by_year'].setdefault(y, {})
            dst['adoptions_by_year'][y][t] = dst['adoptions_by_year'][y].get(t, 0) + 1
            return


def migrate_incomes(cohorts_by_zsp, zsp_data, year):
    """Move buildings low -> mid/high toward the SSP2 target.

    Migrants are drawn REPRESENTATIVELY from the whole cohort (adopted and
    non-adopted alike, probability = adopted share) - income mobility does
    not select against AC owners. Restricting migration to non-adopters
    (first version) mechanically inflated the remaining low group's
    adoption rate. When an adopted building migrates, one ledger unit
    (install year + tech, drawn proportionally) moves with it, so ledger
    sums stay consistent with adopted counts everywhere.

    Returns (migrated, blocked): buildings relabelled, and moves skipped
    because no matching destination cohort exists in the tract.
    """
    migrated = 0
    blocked = 0
    for zsp_id, zsp_cohorts in cohorts_by_zsp.items():
        proj = zsp_data[zsp_id].get('pct_low_income_proj')
        if not proj:
            continue
        total = sum(c['count'] for c in zsp_cohorts)
        low_cohorts = [c for c in zsp_cohorts if c['income'] == 'low']
        current_low = sum(c['count'] for c in low_cohorts)
        moves = int(current_low - target_low_share(proj, year) * total)
        if moves <= 0:
            continue

        # destination lookup: same tract/archetype/btype/tenure/newbuild flag
        dest = {}
        for c in zsp_cohorts:
            key = (c['archetype'], c['btype'], c['ownership'],
                   bool(c.get('newbuild')), c['income'])
            dest[key] = c

        # take from the largest low cohorts first
        for c in sorted(low_cohorts, key=lambda c: c['count'], reverse=True):
            if moves <= 0:
                break
            take = min(c['count'], moves)
            for _ in range(take):
                to_high = np.random.random() < MIGRATE_HIGH_SHARE
                base = (c['archetype'], c['btype'], c['ownership'],
                        bool(c.get('newbuild')))
                target = (dest.get(base + ('high' if to_high else 'mid',))
                          or dest.get(base + ('mid' if to_high else 'high',)))
                if target is None:
                    blocked += 1
                    continue
                # representative draw: migrant is an adopter with
                # probability = cohort's current adopted share
                adopted_migrant = (c['adopted_count'] > 0 and
                                   np.random.random() < c['adopted_count'] / c['count'])
                c['count'] -= 1
                target['count'] += 1
                if adopted_migrant:
                    c['adopted_count'] -= 1
                    target['adopted_count'] += 1
                    _move_one_ledger_unit(c, target, np.random.random())
                migrated += 1
                moves -= 1
    return migrated, blocked


def get_new_dwellings(year):
    """New dwellings completed in a year (constant or per-year dict)."""
    if isinstance(NEW_DWELLINGS_PER_YEAR, dict):
        return NEW_DWELLINGS_PER_YEAR.get(year, 0)
    return NEW_DWELLINGS_PER_YEAR


def preinstalled_share(year):
    """Share of new dwellings arriving with cooling, linear ramp to 2050."""
    y0, y1 = NEW_BUILD_START, 2050
    s0, s1 = PREINSTALLED_SHARE_START, PREINSTALLED_SHARE_2050
    if year <= y0:
        return s0
    if year >= y1:
        return s1
    return s0 + (s1 - s0) * (year - y0) / (y1 - y0)


# =============================================================================
# COHORT CREATION
# =============================================================================

def load_building_counts():
    """Read the per-tract building counts produced by the preprocessing pipeline.

    Returns dict: ZGEB_ID (str) -> {'SFH': n, 'MFH_small': n, 'MFH_large': n}
    """
    df = pd.read_csv(BUILDING_COUNTS_CSV, dtype={'ZGEB_ID': str})
    counts = {}
    for _, r in df.iterrows():
        counts[r['ZGEB_ID']] = {'SFH': int(r['SFH']),
                                'MFH_small': int(r['MFH_small']),
                                'MFH_large': int(r['MFH_large'])}
    return counts


def create_cohorts(zsp_data, building_counts):
    """
    Create cohorts for each ZSP.

    A cohort is defined by: ZSP × archetype × income × ownership.
    Cohort sizes come from the REAL per-tract building counts (MA20 x
    Realnutzung), split by the district's construction-age shares (register
    data, DISTRICT_AGE_SHARES), the tract's census income
    distribution, and OWNERSHIP_BY_INCOME (assumption).

    Tracts without building counts, or with zero residential buildings,
    are skipped.

    Args:
        zsp_data: Dict from prepare_zsp_for_simulation()
        building_counts: Dict from load_building_counts()

    Returns:
        List of cohort dictionaries
    """
    cohorts = []
    cohort_id = 0
    skipped = 0
    dw_factors, dw_fallback = load_dwelling_factors()
    ma37_age = load_ma37_age_shares()

    for zsp_id, zsp_attrs in zsp_data.items():
        counts_by_type = building_counts.get(str(zsp_id))
        if counts_by_type is None or sum(counts_by_type.values()) == 0:
            skipped += 1
            continue
        total_bldgs = sum(counts_by_type.values())

        income_dist = zsp_attrs['income_distribution']
        # per-tract tenure: citywide income-conditional table rescaled to the
        # tract's register tenure totals (see tract_ownership_table)
        tract_own = tract_ownership_table(zsp_id, income_dist)

        # Exact (fractional) size of every possible cohort in this tract:
        # real type count x age share x income share x ownership share
        fractions = []
        # Age split: MA37 per-tract shares when available (per SFH/MFH),
        # else the district marginals
        district_shares = DISTRICT_AGE_SHARES.get(zsp_attrs['district_id'], VIENNA_AGE_SHARES)

        for btype, n_type in counts_by_type.items():
            if n_type == 0:
                continue
            bldg_type = 'SFH' if btype == 'SFH' else 'MFH'
            age_shares = ma37_age.get((str(zsp_id), bldg_type), district_shares)
            for age_class, age_share in age_shares.items():
                archetype = AGE_TO_ARCHETYPE[btype][age_class]
                for income, income_share in income_dist.items():
                    ownership_dist = tract_own[bldg_type][income]
                    for ownership, own_share in ownership_dist.items():
                        exact = n_type * age_share * income_share * own_share
                        if exact > 0:
                            fractions.append([btype, archetype, income, ownership, exact])

        # Largest-remainder rounding: counts sum to exactly the tract's
        # real building total.
        counts = [int(f[4]) for f in fractions]
        shortfall = total_bldgs - sum(counts)
        remainders = sorted(range(len(fractions)),
                            key=lambda i: fractions[i][4] - counts[i],
                            reverse=True)
        for i in remainders[:shortfall]:
            counts[i] += 1

        for (btype, archetype, income, ownership, _), count in zip(fractions, counts):
            if count < 1:
                continue
            cohorts.append({
                'cohort_id': cohort_id,
                'zsp_id': zsp_id,
                'district_id': zsp_attrs['district_id'],
                'archetype': archetype,
                'btype': btype,
                'income': income,
                'ownership': ownership,
                'count': count,
                # Dwellings per building (reporting only, see loader)
                'dw_per_bldg': dw_factors.get((str(zsp_id), btype),
                                              dw_fallback.get(btype, 1.0)),
                'hot_days_base': zsp_attrs['hot_days'],
                'hot_days_proj': zsp_attrs['hot_days_proj'],
                # Adoption tracking
                'adopted_count': 0,
                'adoptions_by_year': {},  # {year: {tech: count}}
            })
            cohort_id += 1

        # New-build cohorts: empty at start (count grows yearly from
        # NEW_BUILD_START, see add_new_construction). Only in tracts that
        # already hold MFH stock; nb_weight steers the yearly allocation
        # (proportional to MFH count x tract income mix x new-build tenure).
        if NEW_CONSTRUCTION:
            mfh = counts_by_type.get('MFH_small', 0) + counts_by_type.get('MFH_large', 0)
            if mfh > 0:
                for income, income_share in income_dist.items():
                    for ownership, own_share in NEW_BUILD_OWNERSHIP.items():
                        w = mfh * income_share * own_share
                        if w <= 0:
                            continue
                        cohorts.append({
                            'cohort_id': cohort_id,
                            'zsp_id': zsp_id,
                            'district_id': zsp_attrs['district_id'],
                            'archetype': 'MFH_post2000',
                            'btype': 'MFH_large',
                            'income': income,
                            'ownership': ownership,
                            'count': 0,
                            'dw_per_bldg': NEW_BUILD_DW_PER_BLDG,
                            'hot_days_base': zsp_attrs['hot_days'],
                            'hot_days_proj': zsp_attrs['hot_days_proj'],
                            'adopted_count': 0,
                            'adoptions_by_year': {},
                            'newbuild': True,
                            'nb_weight': w,
                        })
                        cohort_id += 1

    if skipped:
        print(f"Skipped {skipped} tracts without residential building counts")

    return cohorts


# =============================================================================
# TPB CALCULATIONS
# =============================================================================

# ---------------------------------------------------------------------------
# 5RC indoor-discomfort coupling (added 2026-09-11). The attitude heat term
# previously used OUTDOOR hot days, identical for every building in a tract.
# The 5RC building-physics model (same runs the optimization model consumes:
# AUT_2020_Nocooling/output_vienna, overheating degree-hours >26C indoor,
# no active cooling) shows archetypes overheat differently. The lookup table
# simulation/data/discomfort_5rc.csv holds Kh per (btype, age class) for 9
# climate points (3 climate models x 3 periods), indexed by each weather
# series' hot-day count (29-86).
# DESIGN: the attitude term uses each archetype's RELATIVE overheating
# increase over its own baseline-climate (H0) level:
#   pressure = (Kh_a(HD) - Kh_a(H0)) / Kh_a(H0)
# not absolute Kh levels - the levels embed the strong claim that post-2000
# envelopes overheat ~3x Gruenderzeit stock (minimal-shading assumption,
# radiation caveat); the relative response per additional hot day is the
# robust part of the physics. Old buildings gain discomfort ~50% faster in
# relative terms -> pre-1981 cohorts become the more heat-responsive ones.
# Curves are linearly interpolated and extrapolated from the two nearest
# points. USE_5RC_DISCOMFORT=False restores the outdoor hot-day formula.
USE_5RC_DISCOMFORT = True
DISCOMFORT_5RC_CSV = Path(__file__).parent / 'data' / 'discomfort_5rc.csv'
# Restrict the curve to one 5RC climate series (prefix of climate_point,
# e.g. 'ICHEC_RCP85' or 'MOHC_RCP85'); None = pool all 9 points.
DISCOMFORT_CLIMATE_FILTER = None

# ---------------------------------------------------------------------------
# Passive-measure scenarios (added 2026-09-13, mechanism reworked same day).
# The 5RC passive packages (external shading z=0.25; _high additionally
# low-e glazing - see 5RC/Cooling/run_passive_scenarios.py) reduce indoor
# overheating. Uptake is EXOGENOUS: from RENOVATION_START, a share
# s(t) = min(1, RENOVATION_RATE*(t-RENOVATION_START)) of ALL EXISTING
# residential stock (every age class - shading is a light retrofit, not a
# facade renovation; post-2000 stock benefits most in the 5RC data) has the
# package installed. New-build cohorts (2025+) are EXCLUDED: they keep their
# pre-installed cooling channel, and retrofitting them before 2050 is
# implausible.
# MECHANISM - "satisfied need" (hazard channel, NOT attitude): the equipped
# share of a cohort buys active cooling only in proportion to its REMAINING
# overheating, need_ratio = Kh_passive(H)/Kh_base(H) (same-year levels):
#   adoption_probability *= 1 - s(t) * (1 - need_ratio)
# Self-limiting under warming: shading helps relatively less in extreme
# heat, so need_ratio -> 1 and the dampening weakens - passive delays and
# reduces AC uptake, never eliminates it. An earlier attitude-blend variant
# was retired: anything routed through attitude (weight 0.25, capped,
# norm-dominated) is invisible next to run noise.
# s=0 before 2025 -> hindcast bit-identical, no recalibration.
PASSIVE_SCENARIO = 'none'          # 'none' | 'passive_low' | 'passive_high'
RENOVATION_RATE = 0.015            # share of existing stock equipped per year
RENOVATION_START = 2025
DISCOMFORT_PASSIVE_CSVS = {
    'passive_low': Path(__file__).parent / 'data' / 'discomfort_5rc_passive_low.csv',
    'passive_high': Path(__file__).parent / 'data' / 'discomfort_5rc_passive_high.csv',
}

# Residual discomfort of ADOPTERS (REPORTING ONLY, feeds unmet_kh; no effect
# on adoption dynamics). From the 5RC with-cooling runs: fixed installs
# (split/HP/central) = properly sized -> kh_unmet_by_100 (~0); portables =
# one-room partial cooling -> proxied by the half-capacity residual
# kh_unmet_by_50 (ASSUMPTION). No interaction with passive scenarios
# (second-order, ignored). Missing file -> adopters count as fully met.
DISCOMFORT_UNMET_CSV = Path(__file__).parent / 'data' / 'discomfort_5rc_unmet.csv'

# Cooling ELECTRICITY (reporting only, added 2026-09-14): thermal cooling
# demand per building from the 5RC with-cooling runs (cooling_kwh_by_100,
# properly sized unit), divided by the technology's COP. COPs and their
# annual improvement are taken from the optimization model
# (data/technologies.py) so both models use identical efficiencies.
# Portables additionally deliver only part-room cooling -> their demand is
# scaled by PORTABLE_SERVICE_SHARE (ASSUMPTION: one room, not the dwelling).
COOLING_DEMAND_CSV = Path(__file__).parent / 'data' / 'cooling_demand_5rc.csv'
COOLING_DEMAND_PASSIVE_CSVS = {
    'passive_low': Path(__file__).parent / 'data' / 'cooling_demand_5rc_passive_low.csv',
    'passive_high': Path(__file__).parent / 'data' / 'cooling_demand_5rc_passive_high.csv',
}
TECH_COP_2025 = {'portable_ac': 2.5, 'split_ac': 4.0,
                 'central_cooling': 4.5, 'heat_pump': 5.0}
TECH_COP_IMPROVEMENT = {'portable_ac': 0.0, 'split_ac': 0.015,
                        'central_cooling': 0.015, 'heat_pump': 0.02}
PORTABLE_SERVICE_SHARE = 0.5
# Comfort counterpart of the service share (added 2026-11-02): share of the
# dwelling's uncooled overheating a portable owner KEEPS - the rooms the one
# room device does not reach. ASSUMPTION, aligned with PORTABLE_SERVICE_SHARE.
PORTABLE_KH_SHARE = 0.5
# 5RC cooling demand is per ARCHETYPE BUILDING; convert to per dwelling with
# the archetype's own dwelling count (same values the optimization uses).
DW_PER_BLDG_5RC = {'SFH': 1.5, 'MFH_small': 9.0, 'MFH_large': 42.6}

# Comfort threshold for the 'comfort poverty' indicator: dwellings enduring
# more than this many degree-hours above 26 C per year count as not
# adequately cooled (same value as the optimization model's COMFORT_KH).
COMFORT_KH_THRESHOLD = 300

_ARCH_AGE = {'pre1980': 'pre1981', '1980_2000': '1981_2000', 'post2000': 'post2000'}
_DISCOMFORT_CURVES = None


def _read_curve_file(path):
    """(btype, age) -> (hd_array, kh_array) from one discomfort CSV."""
    df = pd.read_csv(path)
    if DISCOMFORT_CLIMATE_FILTER:
        df = df[df.climate_point.str.startswith(DISCOMFORT_CLIMATE_FILTER)]
    curves = {}
    g = df.groupby(['btype', 'age', 'hot_days']).kh.mean().reset_index()
    for (bt, age), grp in g.groupby(['btype', 'age']):
        grp = grp.sort_values('hot_days')
        curves[(bt, age)] = (grp.hot_days.to_numpy(float),
                             grp.kh.to_numpy(float))
    return curves


def _load_discomfort_curves():
    """{'base': {...}, 'passive': {...}|None} archetype curve sets."""
    global _DISCOMFORT_CURVES
    if _DISCOMFORT_CURVES is not None:
        return _DISCOMFORT_CURVES
    sets = {'base': {}, 'passive': None, 'unmet': None}
    if USE_5RC_DISCOMFORT and DISCOMFORT_5RC_CSV.exists():
        sets['base'] = _read_curve_file(DISCOMFORT_5RC_CSV)
        msg = (f"Attitude heat term: 5RC indoor discomfort "
               f"({len(sets['base'])} archetype curves)")
        if PASSIVE_SCENARIO in DISCOMFORT_PASSIVE_CSVS:
            sets['passive'] = _read_curve_file(
                DISCOMFORT_PASSIVE_CSVS[PASSIVE_SCENARIO])
            msg += (f" | passive scenario {PASSIVE_SCENARIO}, "
                    f"{RENOVATION_RATE:.1%}/yr of existing stock equipped "
                    f"(need-factor on adoption hazard)")
        if DISCOMFORT_UNMET_CSV.exists():
            # two curves per archetype: (hd, kh_full, kh_half)
            df = pd.read_csv(DISCOMFORT_UNMET_CSV)
            if DISCOMFORT_CLIMATE_FILTER:
                df = df[df.climate_point.str.startswith(DISCOMFORT_CLIMATE_FILTER)]
            unmet = {}
            g = (df.groupby(['btype', 'age', 'hot_days'])
                   [['kh_unmet_full', 'kh_unmet_half']].mean().reset_index())
            for (bt, age), grp in g.groupby(['btype', 'age']):
                grp = grp.sort_values('hot_days')
                unmet[(bt, age)] = (grp.hot_days.to_numpy(float),
                                    grp.kh_unmet_full.to_numpy(float),
                                    grp.kh_unmet_half.to_numpy(float))
            sets['unmet'] = unmet
        print(msg)
    _DISCOMFORT_CURVES = sets
    return sets


def _interp_extrap(x, xs, ys):
    """Linear interpolation with linear extrapolation at both ends."""
    if x <= xs[0]:
        return ys[0] + (ys[1] - ys[0]) * (x - xs[0]) / (xs[1] - xs[0])
    if x >= xs[-1]:
        return ys[-1] + (ys[-1] - ys[-2]) * (x - xs[-1]) / (xs[-1] - xs[-2])
    return float(np.interp(x, xs, ys))


def discomfort_pressure(hot_days, btype, archetype):
    """Archetype-specific relative overheating increase vs baseline climate;
    None if the coupling is off or the curve is missing (caller falls back
    to the outdoor hot-day formula)."""
    sets = _load_discomfort_curves()
    curves = sets['base']
    age = _ARCH_AGE.get(archetype.split('_', 1)[1] if '_' in archetype else '')
    key = (btype if btype in ('MFH_small', 'MFH_large') else 'SFH', age)
    if key not in curves:
        return None
    xs, ys = curves[key]
    kh = _interp_extrap(hot_days, xs, ys)
    kh0 = _interp_extrap(BASELINE_HOT_DAYS, xs, ys)
    if kh0 <= 0:
        return None
    return max(0.0, (kh - kh0) / kh0)


def cohort_unmet_kh(hot_days, btype, archetype, year, newbuild=False,
                    passive_active=True):
    """Overheating degree-hours (Kh/yr) suffered by ONE non-cooled dwelling
    of this cohort this year - the 'unmet cooling need' level (comparable
    to the optimization model's unmet_kh_households). Uses the base curve;
    under a passive scenario the equipped share s(t) sits on the passive
    curve instead (new-build cohorts excluded from passive). Returns 0 if
    the coupling is off / curve missing."""
    sets = _load_discomfort_curves()
    age = _ARCH_AGE.get(archetype.split('_', 1)[1] if '_' in archetype else '')
    key = (btype if btype in ('MFH_small', 'MFH_large') else 'SFH', age)
    if key not in sets['base']:
        return 0.0
    xs, ys = sets['base'][key]
    kh = max(0.0, _interp_extrap(hot_days, xs, ys))
    if (passive_active and not newbuild and sets['passive'] is not None
            and year is not None and year >= RENOVATION_START
            and key in sets['passive']):
        s = min(1.0, RENOVATION_RATE * (year - RENOVATION_START))
        if s > 0:
            pxs, pys = sets['passive'][key]
            kh_p = max(0.0, _interp_extrap(hot_days, pxs, pys))
            kh = (1 - s) * kh + s * kh_p
    return kh


def cohort_adopter_kh(hot_days, btype, archetype, n_portable, n_fixed):
    """Residual discomfort (Kh x units) of a cohort's ADOPTERS.

    Fixed installs (split/HP/central) carry the full-capacity residual (~0).
    Portables carry HALF the dwelling's uncooled overheating: a portable is
    one room cooled fully, the remaining rooms uncooled (PORTABLE_KH_SHARE,
    consistent with PORTABLE_SERVICE_SHARE = 0.5 on the electricity side).
    FIX 2026-11-02: previously portables used the half-CAPACITY residual
    kh_unmet_by_50 (~5% of base) - that curve describes an undersized unit
    serving the WHOLE dwelling, not a one-room device; it contradicted the
    electricity accounting. Reporting only, no effect on adoption dynamics.
    Passive interaction remains ignored (second order).
    Returns 0 if the curves are missing."""
    sets = _load_discomfort_curves()
    if n_portable == 0 and n_fixed == 0:
        return 0.0
    age = _ARCH_AGE.get(archetype.split('_', 1)[1] if '_' in archetype else '')
    key = (btype if btype in ('MFH_small', 'MFH_large') else 'SFH', age)
    total = 0.0
    if n_fixed > 0 and sets['unmet'] is not None and key in sets['unmet']:
        xs, y_full, y_half = sets['unmet'][key]
        total += n_fixed * max(0.0, _interp_extrap(hot_days, xs, y_full))
    if n_portable > 0 and key in sets['base']:
        bxs, bys = sets['base'][key]
        kh_base = max(0.0, _interp_extrap(hot_days, bxs, bys))
        total += n_portable * PORTABLE_KH_SHARE * kh_base
    return total


_COOLING_CURVES = None


def _load_cooling_curves():
    """{'base': {...}, 'passive': {...}|None} cooling-demand curves
    (kWh thermal per building per year) by (btype, age)."""
    global _COOLING_CURVES
    if _COOLING_CURVES is not None:
        return _COOLING_CURVES
    sets = {'base': {}, 'passive': None}

    def read(path):
        df = pd.read_csv(path)
        if DISCOMFORT_CLIMATE_FILTER:
            df = df[df.climate_point.str.startswith(DISCOMFORT_CLIMATE_FILTER)]
        out = {}
        g = df.groupby(['btype', 'age', 'hot_days']).cooling_kwh.mean().reset_index()
        for (bt, age), grp in g.groupby(['btype', 'age']):
            grp = grp.sort_values('hot_days')
            out[(bt, age)] = (grp.hot_days.to_numpy(float),
                              grp.cooling_kwh.to_numpy(float))
        return out

    if COOLING_DEMAND_CSV.exists():
        sets['base'] = read(COOLING_DEMAND_CSV)
        if PASSIVE_SCENARIO in COOLING_DEMAND_PASSIVE_CSVS:
            p = COOLING_DEMAND_PASSIVE_CSVS[PASSIVE_SCENARIO]
            if p.exists():
                sets['passive'] = read(p)
    _COOLING_CURVES = sets
    return sets


def cohort_electricity_kwh(hot_days, btype, archetype, year, tech_units,
                           newbuild=False, passive_active=True):
    """Cooling electricity (kWh/yr) of a cohort: for each technology,
    buildings holding it x 5RC thermal demand per building / COP.
    tech_units maps technology -> number of BUILDINGS. Computed entirely at
    building level (fix 2026-10-22, review finding 18: the old version
    divided the per-building demand by the FIXED 5RC archetype dwelling
    count while the caller multiplied units by the TRACT's register-based
    factor - two different numbers, so the intended cancellation failed and
    citywide electricity was overstated ~20%, tracts up to +/-90%).
    Reporting only."""
    sets = _load_cooling_curves()
    age = _ARCH_AGE.get(archetype.split('_', 1)[1] if '_' in archetype else '')
    key = (btype if btype in ('MFH_small', 'MFH_large') else 'SFH', age)
    if key not in sets['base'] or not tech_units:
        return 0.0
    xs, ys = sets['base'][key]
    demand = max(0.0, _interp_extrap(hot_days, xs, ys))
    if (passive_active and not newbuild and sets['passive'] is not None
            and key in sets['passive'] and year is not None
            and year >= RENOVATION_START):
        s = min(1.0, RENOVATION_RATE * (year - RENOVATION_START))
        pxs, pys = sets['passive'][key]
        demand = (1 - s) * demand + s * max(0.0, _interp_extrap(hot_days, pxs, pys))
    total = 0.0
    for tech, n in tech_units.items():
        if n <= 0 or tech not in TECH_COP_2025:
            continue
        cop = TECH_COP_2025[tech] * (1 + TECH_COP_IMPROVEMENT[tech]) ** (year - 2025)
        d = demand * (PORTABLE_SERVICE_SHARE if tech == 'portable_ac' else 1.0)
        total += n * d / cop
    return total


def passive_need_factor(hot_days, btype, archetype, year, active=True):
    """'Satisfied need' dampening of the adoption hazard under a passive
    scenario: the equipped share s(t) of a cohort adopts only in proportion
    to its remaining overheating (need_ratio = Kh_passive/Kh_base, same-year
    levels). Returns 1.0 when passive is off / before RENOVATION_START /
    no curve. Caller must exclude new-build cohorts."""
    sets = _load_discomfort_curves()
    if (not active or sets['passive'] is None or year is None
            or year < RENOVATION_START):
        return 1.0
    s = min(1.0, RENOVATION_RATE * (year - RENOVATION_START))
    if s <= 0:
        return 1.0
    age = _ARCH_AGE.get(archetype.split('_', 1)[1] if '_' in archetype else '')
    key = (btype if btype in ('MFH_small', 'MFH_large') else 'SFH', age)
    if key not in sets['base'] or key not in sets['passive']:
        return 1.0
    xs, ys = sets['base'][key]
    kh_base = _interp_extrap(hot_days, xs, ys)
    if kh_base <= 0:
        return 1.0
    pxs, pys = sets['passive'][key]
    need = max(0.0, min(1.0, _interp_extrap(hot_days, pxs, pys) / kh_base))
    return 1.0 - s * (1.0 - need)


def comfort_score(income, year=None):
    """Comfort aspiration, drifting upward from COMFORT_DRIFT_START.

    Adaptive preferences over time: as AC normalizes, the baseline desire of
    low/mid income households rises toward the high-income comfort standard
    (which stays at 0.90 - it IS the standard). year=None or
    year < COMFORT_DRIFT_START returns the calibrated static score
    (hindcast/seed unchanged)."""
    base = COMFORT_SCORES[income]
    if year is None or year < COMFORT_DRIFT_START:
        return base
    rate = (COMFORT_DRIFT_PER_YEAR[income]
            if isinstance(COMFORT_DRIFT_PER_YEAR, dict)
            else COMFORT_DRIFT_PER_YEAR)
    return base + rate * (year - COMFORT_DRIFT_START + 1)


def calculate_attitude(hot_days, comfort_level='mid', year=None,
                       btype=None, archetype=None):
    """Calculate attitude score based on climate and comfort need.
    With the 5RC coupling on and an archetype given, the heat term is the
    archetype's relative indoor overheating increase; otherwise the outdoor
    hot-day formula."""
    climate_pressure = None
    if btype is not None and archetype is not None:
        climate_pressure = discomfort_pressure(hot_days, btype, archetype)
    if climate_pressure is None:
        climate_pressure = max(0, (hot_days - BASELINE_HOT_DAYS) / BASELINE_HOT_DAYS)
    attitude = comfort_score(comfort_level, year) + gamma_eff(year) * climate_pressure
    if ATTITUDE_LINEAR:
        # Round 19 (2026-11-10): no transform at all. Both the hard cut and
        # the saturating bound compress the climate signal exactly where it
        # matters: at 38 vs 53 hot days the exponential returns 0.71 vs 0.92
        # for low income and 0.82 vs 0.95 for high, so a 48 percent difference
        # in endured heat arrives as a tenth of a point of desire. Linear keeps
        # the full separation (+0.79 for every income group). Attitude is a
        # latent index, not a probability, so it may exceed 1; the bound now
        # sits on the adoption probability instead.
        return attitude
    if ATTITUDE_SOFT_CAP:
        # TEST 2026-10-22 (review finding 16): saturating bound instead of the
        # hard cut. min(x, 1) discards everything above 1.0, which by 2050
        # erases the difference between 38 and 53 hot days - at the corrected
        # climate levels most cohorts sit above the cap in BOTH scenarios, so
        # scenario separation on adoption collapses to noise (-0.13 pp).
        # 1 - exp(-k*x) keeps the ordering (more heat -> more desire, always)
        # while staying < 1. k = 1.609 makes x = 1.0 map to 0.8, i.e. the old
        # "saturated" level is reached at 80% desire with headroom above.
        # NOT CALIBRATED - hindcast moves; test runs read only the RCP85-RCP45
        # DIFFERENCE, not levels. Decide keep-or-revert on that gap.
        return 1.0 - math.exp(-1.609 * attitude)
    return min(attitude, 1.0)


def calculate_pbc(income, ownership, year=None, consent=False, subsidy=0.0):
    """Calculate perceived behavioral control.

    From PRICE_START_YEAR on, falling equipment prices ease the cost barrier:
    PBC is multiplied by (1 + PRICE_SENSITIVITY * (1 - price_index)).
    year=None or year <= 2025 leaves PBC unchanged (hindcast/calibration).
    Policy: consent reform lifts the ownership effect, a subsidy lowers the
    perceived price (caller passes subsidy only for the targeted income)."""
    income_score = _ramp_val(INCOME_SCORES, INCOME_TARGET, year)[income]
    ownership_effect = effective_ownership_effect(income, ownership, consent,
                                                  year)
    pbc = income_score * ownership_effect
    if year is not None and year >= PRICE_START_YEAR:
        # subsidy covers fixed installations only (portables excluded), so it
        # reduces the perceived price in proportion to the fixed share of the
        # income group's technology mix
        fixed_share = 1.0 - permission_free_share(income)
        pidx = price_index(income, year) * (1 - subsidy * fixed_share)
        pbc *= 1 + PRICE_SENSITIVITY * (1 - pidx)
    # Round 22 (2026-11-10): cap removed. min(pbc, 1) bit exactly where price
    # and subsidies act - a high income owner is already at 0.90 in 2025, so a
    # 25 percent price fall was discarded. PBC is a latent index, not a
    # probability; the bound now sits on the adoption probability instead.
    return pbc if PBC_UNCAPPED else min(pbc, 1.0)


def calculate_diffusion(year, archetype):
    """RETIRED 2026-08-19 - no longer called. Was the exogenous market
    S-curve (midpoint 2037, shared with the optimization model); replaced by
    endogenous TPB diffusion + ADOPTION_RATE_SCALE. Kept for comparison runs.
    """
    base_diffusion = 1 / (1 + np.exp(-0.3 * (year - 2037)))
    multiplier = DIFFUSION_MULTIPLIERS.get(archetype, 1.0)
    return base_diffusion * multiplier


def compute_zsp_rates(cohorts):
    """Adoption rate per ZSP, computed in ONE pass over all cohorts.

    Called once at the start of each simulated year. All cohorts then see the
    same start-of-year state (synchronous update). This replaces the previous
    per-cohort recomputation, which was O(n_cohorts^2) per year - prohibitive
    for full Vienna (~20,000 cohorts) - and made results depend on cohort
    processing order within the year.
    """
    totals = {}
    adopted = {}
    for c in cohorts:
        z = c['zsp_id']
        totals[z] = totals.get(z, 0) + c['count']
        adopted[z] = adopted.get(z, 0) + c['adopted_count']
    return {z: (adopted[z] / totals[z] if totals[z] > 0 else 0.0) for z in totals}


def get_neighbor_adoption_rate(zsp_rates, zsp_id, adjacency):
    """Subjective norm: 70% own ZSP rate + 30% mean of adjacent ZSPs,
    normalised by the visibility threshold SN_VISIBILITY_REF (perception
    saturates - at ~30% neighbourhood adoption the norm feels universal).

    zsp_rates is the per-year dict from compute_zsp_rates(). Adjacent tracts
    that are not simulated count as 0.0 (same as previous behaviour).
    """
    own_rate = zsp_rates.get(zsp_id, 0.0)

    adj_zsp_ids = adjacency.get(zsp_id, [])
    if adj_zsp_ids:
        adj_rate = float(np.mean([zsp_rates.get(a, 0.0) for a in adj_zsp_ids]))
    else:
        adj_rate = own_rate

    raw = 0.7 * own_rate + 0.3 * adj_rate
    # Round 15 (2026-11-09): saturating form replaces the hard cap. min(x,1)
    # froze SN at 1.0 once a neighbourhood passed SN_VISIBILITY_REF (~2035
    # citywide), pinning the model's largest intention term for the entire
    # reporting period - adoption then degenerated to lambda * N_elig and the
    # model went inert to every parameter except lambda. Same fix as the
    # attitude soft cap (finding 16): close to the old form in the calibrated
    # 1.8-10% window, keeps rising above it. v keeps its meaning as the
    # visibility scale (raw = v now maps to SN = 0.63 instead of 1.0).
    if SN_LINEAR:
        return raw / SN_VISIBILITY_REF
    return 1.0 - math.exp(-raw / SN_VISIBILITY_REF)


# =============================================================================
# INITIAL STOCK
# =============================================================================

# Citywide share of buildings that already have cooling at simulation start
# (SEED_YEAR = 2010). Set below the first observed anchor (1.8% of Vienna
# households in 2012, Stadt Wien Energiebericht) - the anchor is a target the
# hindcast must reach, not the seed itself. Calibration knob #2.
# Calibration log: 0.012 (round 1) -> 0.010 (round 2, offsets the higher scale)
INITIAL_AC_RATE = 0.010


def apply_initial_stock(cohorts):
    """Seed the SEED_YEAR (2010) starting stock from the model's own drivers.

    Each cohort is weighted by the non-social part of its intention:
        weight = beta_A * Attitude(HD(SEED_YEAR), income) + beta_PBC * PBC(income, ownership)
    (the subjective-norm term is omitted - there is no adoption history yet).

    Seeding is a per-building Bernoulli draw on the scaled weight. At a ~1%
    seed rate the earlier largest-remainder rounding degenerates to a
    deterministic "top cohorts by weight" allocation (cold/low-income tracts
    would get exactly zero seeds); the stochastic draw keeps the same expected
    weighting but disperses the seed spatially. Realised total is logged by
    the caller and varies slightly around the target between runs.

    Install years are spread over 2005..SEED_YEAR so initial units expire
    gradually (portable AC, 10y lifetime: 2005 installs expire 2015 - after
    the 2012 anchor, avoiding an expiry cliff inside the calibration window).
    """
    weights = []
    for c in cohorts:
        hd_seed = get_hot_days(c['hot_days_proj'], SEED_YEAR)
        A = calculate_attitude(hd_seed, comfort_level=c['income'],
                               btype=c['btype'], archetype=c['archetype'])
        PBC = calculate_pbc(c['income'], c['ownership'])
        weights.append(BETA_ATTITUDE * A + BETA_PBC * PBC)

    total_buildings = sum(c['count'] for c in cohorts)
    weighted_sum = sum(w * c['count'] for w, c in zip(weights, cohorts))
    if total_buildings == 0 or weighted_sum == 0:
        return 0
    scale = INITIAL_AC_RATE * total_buildings / weighted_sum

    seeded = 0
    for c, w in zip(cohorts, weights):
        p_seed = min(scale * w, 1.0)
        n = int(np.sum(np.random.random(c['count']) < p_seed))
        if n <= 0:
            continue
        c['adopted_count'] = n
        seeded += n

        # Existing units: technology by income preference, bought 2005..SEED_YEAR
        # (SEED_YEAR is well before PRICE_START_YEAR, so tech_shares returns
        # the TECH_PREFERENCE mix unchanged here)
        prefs = tech_shares(c['income'], c['btype'], SEED_YEAR)
        techs = list(prefs.keys())
        tech_weights = list(prefs.values())
        install_years = np.random.choice(np.arange(2005, SEED_YEAR + 1), size=n)
        tech_assignments = np.random.choice(techs, size=n, p=tech_weights)
        for y, tech in zip(install_years, tech_assignments):
            y = int(y)
            c['adoptions_by_year'].setdefault(y, {})
            c['adoptions_by_year'][y][tech] = c['adoptions_by_year'][y].get(tech, 0) + 1

    return seeded


# =============================================================================
# LIFETIME TRACKING
# =============================================================================

# Share of households that immediately replace a unit at end-of-life instead
# of dropping out of the adopter pool. Replacement is a different decision
# than first adoption (the household has already adopted once and lives with
# the comfort). Basis: 93% user satisfaction in the Daikin Austria owner
# survey 2026; calibratable.
REPURCHASE_RATE = 0.90


def check_expirations(cohorts, year):
    """Process equipment end-of-life for all cohorts.

    A unit reaching its lifetime is replaced immediately with probability
    REPURCHASE_RATE (technology re-drawn from the cohort's income preference,
    install year = current year - allows tech switching at replacement).
    Only the remainder truly exits and must re-adopt through the normal
    TPB decision process.

    Returns (exits, repurchases): buildings that left the adopter pool and
    units replaced like-for-like this year.
    """
    total_exits = 0
    total_repurchases = 0

    for cohort in cohorts:
        adoptions = cohort['adoptions_by_year']
        expired_this_year = 0
        expired_central = 0

        for adopt_year, tech_counts in list(adoptions.items()):
            if adopt_year == year:
                continue  # units installed this year (repurchases) never expire same-year
            for tech, count in list(tech_counts.items()):
                lifetime = TECH_LIFETIME[tech]   # KeyError is correct here:
                # a technology with no declared lifetime must not silently
                # inherit a default (see review finding 2)
                if year - adopt_year >= lifetime:
                    # These expire
                    if tech == 'central_cooling':
                        expired_central += count
                    else:
                        expired_this_year += count
                    del tech_counts[tech]

            # Clean up empty years
            if not tech_counts:
                del adoptions[adopt_year]

        # Central plants: renewed like-for-like by the building owner
        # (plant maintenance/replacement, no household decision, no exit)
        if expired_central > 0:
            adoptions.setdefault(year, {})
            adoptions[year]['central_cooling'] = \
                adoptions[year].get('central_cooling', 0) + expired_central
            total_repurchases += expired_central

        if expired_this_year == 0:
            continue

        # Immediate replacement decision
        repurchased = int(np.random.binomial(expired_this_year, REPURCHASE_RATE))
        exits = expired_this_year - repurchased

        if repurchased > 0:
            # Same permission logic as first purchase: the blocked
            # fixed-install share of replacers falls back to portables
            # (fix 2026-09-02 - previously replacements bypassed the
            # tenure barrier entirely, drifting renter stock to fixed).
            pol = policy_active(cohort['zsp_id'], year)
            consent = POLICY_CONSENT_REFORM and pol
            subsidy = (POLICY_SUBSIDY_LOW
                       if (pol and cohort['income'] == 'low') else 0.0)
            prefs = permission_conditional_shares(
                tech_shares(cohort['income'], cohort['btype'], year,
                            subsidy=subsidy),
                cohort['ownership'], consent=consent, year=year)
            techs = list(prefs.keys())
            tech_weights = list(prefs.values())
            w_forced = portable_fallback_weight(cohort['income'],
                                                cohort['ownership'],
                                                consent=consent, year=year)
            n_forced = int(np.random.binomial(repurchased, w_forced))
            new_techs = np.concatenate([
                np.random.choice(techs, size=repurchased - n_forced, p=tech_weights),
                np.full(n_forced, 'portable_ac'),
            ]) if n_forced else np.random.choice(techs, size=repurchased, p=tech_weights)
            adoptions.setdefault(year, {})
            for tech in new_techs:
                adoptions[year][tech] = adoptions[year].get(tech, 0) + 1

        # Only true exits leave the adopter pool
        cohort['adopted_count'] -= exits
        cohort['adopted_count'] = max(0, cohort['adopted_count'])
        total_exits += exits
        total_repurchases += repurchased

    return total_exits, total_repurchases


# =============================================================================
# NEW CONSTRUCTION
# =============================================================================

def add_new_construction(nb_cohorts, nb_probs, year):
    """Add this year's completions to the new-build cohorts.

    Buildings = completions / NEW_BUILD_DW_PER_BLDG, allocated across all
    new-build cohorts by one multinomial draw on nb_probs (MFH stock x
    income mix x tenure mix). A binomial preinstalled_share(year) of each
    allocation arrives already cooled: counted adopted immediately, tech
    drawn from PREINSTALLED_TECH, logged in adoptions_by_year so the units
    age and get replaced like any purchase.

    Returns (buildings_added, preinstalled_adopted).
    """
    n_bldg = int(round(get_new_dwellings(year) / NEW_BUILD_DW_PER_BLDG))
    if n_bldg <= 0 or not nb_cohorts:
        return 0, 0

    alloc = np.random.multinomial(n_bldg, nb_probs)
    share = preinstalled_share(year)
    techs = list(PREINSTALLED_TECH.keys())
    tech_weights = list(PREINSTALLED_TECH.values())

    added = 0
    preinstalled = 0
    for cohort, n in zip(nb_cohorts, alloc):
        if n == 0:
            continue
        n = int(n)
        cohort['count'] += n
        added += n

        k = int(np.random.binomial(n, share))
        if k > 0:
            cohort['adopted_count'] += k
            drawn = np.random.choice(techs, size=k, p=tech_weights)
            bucket = cohort['adoptions_by_year'].setdefault(year, {})
            for tech in drawn:
                bucket[tech] = bucket.get(tech, 0) + 1
            preinstalled += k

    return added, preinstalled


# =============================================================================
# SIMULATION
# =============================================================================

def run_simulation(test_mode=True, n_zsps=10, seed=42):
    """
    Run cohort-based simulation.

    Args:
        test_mode: If True, use subset of ZSPs
        n_zsps: Number of ZSPs in test mode
        (cohort sizes come from Geodaten/processed_files/tract_model_input.csv)
        seed: Random seed

    Returns:
        results_zsp: DataFrame with ZSP-level results
        results_yearly: DataFrame with yearly summary
        cohorts: Final cohort state
    """
    np.random.seed(seed)

    # Load ZSP data
    print("Loading ZSP data...")
    gdf = load_zsp_data()

    if test_mode:
        print(f"Test mode: selecting {n_zsps} ZSPs from District 5...")
        gdf = select_test_zsps(gdf, district_id=5, n_zsps=n_zsps)

    zsp_data = prepare_zsp_for_simulation(gdf)
    adjacency = find_adjacent_zsps(gdf)

    # Create cohorts
    print("Creating cohorts...")
    building_counts = load_building_counts()
    cohorts = create_cohorts(zsp_data, building_counts)
    print(f"Created {len(cohorts)} cohorts across {len(zsp_data)} ZSPs")

    total_buildings = sum(c['count'] for c in cohorts)
    print(f"Total buildings: {total_buildings}")

    # New-construction setup: cohort list + normalised allocation weights.
    # District totals follow NEW_BUILD_DISTRICT_SHARES (register data);
    # within a district, weights stay proportional to MFH stock x income x
    # tenure (nb_weight from create_cohorts). Districts absent from the run
    # (test mode) fall back to raw weights, renormalised.
    nb_cohorts = [c for c in cohorts if c.get('newbuild')]
    if NEW_CONSTRUCTION and nb_cohorts:
        w = np.array([c['nb_weight'] for c in nb_cohorts], dtype=float)
        dist_ids = np.array([c['district_id'] for c in nb_cohorts])
        dist_w_sum = {d: w[dist_ids == d].sum() for d in set(dist_ids)}
        target = np.array([NEW_BUILD_DISTRICT_SHARES.get(d, 0.0) for d in dist_ids])
        scale = np.array([target[i] / dist_w_sum[d] if dist_w_sum[d] > 0 else 0.0
                          for i, d in enumerate(dist_ids)])
        w = w * scale
        if w.sum() == 0:  # no simulated district has a share (degenerate test set)
            w = np.array([c['nb_weight'] for c in nb_cohorts], dtype=float)
        nb_probs = w / w.sum()
        print(f"New construction: on from {NEW_BUILD_START} "
              f"({get_new_dwellings(NEW_BUILD_START)} dwellings in {NEW_BUILD_START}, "
              f"Invert-derived series, {len(nb_cohorts)} new-build cohorts, "
              f"district-share allocation)")
    else:
        nb_probs = None

    # Seed SEED_YEAR initial stock (weighted by attitude + PBC, stochastic,
    # expected citywide total = INITIAL_AC_RATE)
    seeded = apply_initial_stock(cohorts)
    print(f"Initial AC stock ({SEED_YEAR}): {seeded} buildings "
          f"({seeded/total_buildings:.2%}, target {INITIAL_AC_RATE:.2%})")

    # Pre-group cohorts by tract once (the per-tract aggregation below was
    # O(n_tracts x n_cohorts) per year - noticeable over 41 years)
    cohorts_by_zsp = {}
    for c in cohorts:
        cohorts_by_zsp.setdefault(c['zsp_id'], []).append(c)

    # Results storage
    results_zsp = []
    results_yearly = []
    results_tech = []
    results_arch = []      # adoption by archetype x income (spider/segment plots)

    # Run simulation
    print("\n=== Running Simulation ===")

    for year in range(START_YEAR, END_YEAR + 1):
        # End-of-life: most units are replaced on the spot (REPURCHASE_RATE);
        # only true exits re-enter the adoption decision process
        expired, repurchased = check_expirations(cohorts, year)

        # New construction: this year's completions enter the stock before
        # the adoption step (they count for norms and denominators this year)
        nb_added, nb_preinstalled = 0, 0
        if NEW_CONSTRUCTION and nb_probs is not None and year >= NEW_BUILD_START:
            nb_added, nb_preinstalled = add_new_construction(nb_cohorts, nb_probs, year)

        # Income growth (SSP2): relabel non-adopted buildings low -> mid/high
        # toward the tract's projected low-income share
        inc_migrated = 0
        if INCOME_MIGRATION and year >= INCOME_MIGRATION_START:
            inc_migrated, inc_blocked = migrate_incomes(cohorts_by_zsp, zsp_data, year)

        # Stock grows with new construction - recompute the denominator
        total_buildings = sum(c['count'] for c in cohorts)

        new_adoptions = 0
        poisson_clipped = 0  # cohort-draws truncated by the remaining stock

        # Per-ZSP adoption rates, once per year (synchronous update)
        zsp_rates = compute_zsp_rates(cohorts)

        for cohort in cohorts:
            # Non-adopted buildings
            non_adopted = cohort['count'] - cohort['adopted_count']
            if non_adopted <= 0:
                continue

            # Apply decision-making ceiling (% of remaining who CAN consider adoption)
            # Kept as a float: the Poisson draw below converts the fractional
            # expectation into whole adopters. Truncating with int() here would
            # permanently freeze small cohorts (e.g. 1 owner building -> int(0.7) = 0).
            pol = policy_active(cohort['zsp_id'], year)
            consent = POLICY_CONSENT_REFORM and pol
            subsidy = POLICY_SUBSIDY_LOW if (pol and cohort['income'] == 'low') else 0.0
            ceiling = effective_ceiling(cohort['income'], cohort['ownership'],
                                        consent, year)
            eligible = non_adopted * ceiling

            # Hot days this year: interpolated from the tract's RCP projection
            hot_days = get_hot_days(cohort['hot_days_proj'], year)

            # Calculate TPB components
            # Adaptive preferences: low-income households scale comfort aspirations
            # to what is attainable, so income maps onto comfort level here.
            # Income also enters through PBC below (affordability/control).
            A = calculate_attitude(hot_days, comfort_level=cohort['income'],
                                   year=year, btype=cohort['btype'],
                                   archetype=cohort['archetype'])
            SN = get_neighbor_adoption_rate(zsp_rates, cohort['zsp_id'], adjacency)
            PBC = calculate_pbc(cohort['income'], cohort['ownership'], year,
                                consent=consent, subsidy=subsidy)

            # Intention. Weights switch regime at BETA_SWITCH_YEAR: the
            # hindcast weights describe a period where heat fluctuated with
            # no trend, the projection uses the meta-analytic TPB weights.
            b_a, b_sn, b_pbc = tpb_weights(year)
            intention = (b_a * A + b_sn * SN + b_pbc * PBC)

            # Adoption probability: intention converted to an annual decision
            # hazard. Diffusion is endogenous (SN grows with adoption); the
            # exogenous market S-curve is retired (see ADOPTION_RATE_SCALE).
            # Round 22: the only bound in the chain now sits here, on the
            # probability, not on the individual TPB terms.
            probability = min(1.0, intention * hazard_scale(year))

            # Passive scenarios: equipped share buys only in proportion to
            # its remaining overheating (new-build cohorts excluded).
            # Under a tract-targeted policy run the programme only exists
            # in the policy tracts.
            if not cohort.get('newbuild'):
                probability *= passive_need_factor(
                    hot_days, cohort['btype'], cohort['archetype'], year,
                    active=(POLICY_TRACTS is None or pol))

            # Expected new adopters
            expected_new = eligible * probability

            # Add some randomness (Poisson-like)
            drawn = int(np.random.poisson(max(0, expected_new)))
            actual_new = min(drawn, non_adopted)  # Can't exceed remaining buildings
            if drawn > non_adopted:
                poisson_clipped += 1

            if actual_new > 0:
                new_adoptions += actual_new
                cohort['adopted_count'] += actual_new

                # Assign technology based on income preference (btype-
                # restricted: no per-flat HP in MFH). Blocked fixed-install
                # intenders who adopt via the portable fallback are forced
                # to portable_ac.
                prefs = permission_conditional_shares(
                    tech_shares(cohort['income'], cohort['btype'], year,
                                subsidy=subsidy),
                    cohort['ownership'], consent=consent, year=year)
                techs = list(prefs.keys())
                weights = list(prefs.values())

                w_forced = portable_fallback_weight(cohort['income'],
                                                    cohort['ownership'],
                                                    consent=consent,
                                                    year=year)
                n_forced = int(np.random.binomial(actual_new, w_forced))
                tech_assignments = np.concatenate([
                    np.random.choice(techs, size=actual_new - n_forced, p=weights),
                    np.full(n_forced, 'portable_ac'),
                ]) if n_forced else np.random.choice(techs, size=actual_new, p=weights)

                if year not in cohort['adoptions_by_year']:
                    cohort['adoptions_by_year'][year] = {}

                for tech in tech_assignments:
                    cohort['adoptions_by_year'][year][tech] = \
                        cohort['adoptions_by_year'][year].get(tech, 0) + 1

        # Calculate ZSP-level results
        for zsp_id in zsp_data.keys():
            zsp_cohorts = cohorts_by_zsp.get(zsp_id, [])
            total = sum(c['count'] for c in zsp_cohorts)
            adopted = sum(c['adopted_count'] for c in zsp_cohorts)

            # Split into bought this year vs carried over from earlier years
            new_this_year = sum(
                sum(c['adoptions_by_year'].get(year, {}).values())
                for c in zsp_cohorts
            )
            carried_over = adopted - new_this_year

            # By income
            low_total = sum(c['count'] for c in zsp_cohorts if c['income'] == 'low')
            low_adopted = sum(c['adopted_count'] for c in zsp_cohorts if c['income'] == 'low')

            # By ownership
            renter_total = sum(c['count'] for c in zsp_cohorts if c['ownership'] == 'private_renter')
            renter_adopted = sum(c['adopted_count'] for c in zsp_cohorts if c['ownership'] == 'private_renter')

            # Installed stock by technology in this tract (buildings)
            tech_stock = {}
            for c in zsp_cohorts:
                for tech_counts in c['adoptions_by_year'].values():
                    for tech, n in tech_counts.items():
                        tech_stock[tech] = tech_stock.get(tech, 0) + n

            results_zsp.append({
                'year': year,
                'zsp_id': zsp_id,
                'district_id': zsp_data[zsp_id]['district_id'],
                'total_buildings': total,
                'adopted': adopted,
                'carried_over': carried_over,
                'new_this_year': new_this_year,
                'adoption_rate': adopted / total if total > 0 else 0,
                'dwellings_adopted': round(sum(c['adopted_count'] * c['dw_per_bldg']
                                               for c in zsp_cohorts)),
                # Tract dwelling stock (MA37-anchored factors; grows with
                # new-build cohorts) - denominator for dwelling-rate maps
                'dwellings_total': round(sum(c['count'] * c['dw_per_bldg']
                                             for c in zsp_cohorts)),
                # Unmet cooling need (dwelling-weighted degree-hours, Kh):
                # non-cooled dwellings x their building's overheating this
                # year (passive-adjusted) + adopters' residual discomfort
                # (portables = half-capacity proxy, fixed installs ~0).
                # Comparable to the optimization's unmet_kh_households.
                'unmet_kh': round(sum(
                    (c['count'] - c['adopted_count']) * c['dw_per_bldg']
                    * cohort_unmet_kh(
                        get_hot_days(zsp_data[zsp_id]['hot_days_proj'], year),
                        c['btype'], c['archetype'], year,
                        newbuild=bool(c.get('newbuild')),
                        passive_active=(POLICY_TRACTS is None
                                        or policy_active(zsp_id, year)))
                    + cohort_adopter_kh(
                        get_hot_days(zsp_data[zsp_id]['hot_days_proj'], year),
                        c['btype'], c['archetype'],
                        n_portable=(p := sum(
                            tc.get('portable_ac', 0)
                            for tc in c['adoptions_by_year'].values()))
                        * c['dw_per_bldg'],
                        n_fixed=(c['adopted_count'] - p) * c['dw_per_bldg'])
                    for c in zsp_cohorts)),
                # Installed stock by technology (buildings holding that tech)
                'stock_portable_ac': tech_stock.get('portable_ac', 0),
                'stock_split_ac': tech_stock.get('split_ac', 0),
                'stock_heat_pump': tech_stock.get('heat_pump', 0),
                'stock_central_cooling': tech_stock.get('central_cooling', 0),
                'hot_days': get_hot_days(zsp_data[zsp_id]['hot_days_proj'], year),
                'pct_low_income': zsp_data[zsp_id]['pct_low_income'],
                'low_income_adoption': low_adopted / low_total if low_total > 0 else 0,
                'renter_adoption': renter_adopted / renter_total if renter_total > 0 else 0,
            })

        # Yearly summary
        total_adopted = sum(c['adopted_count'] for c in cohorts)
        overall_rate = total_adopted / total_buildings

        # City-wide adoption by income
        total_low = sum(c['count'] for c in cohorts if c['income'] == 'low')
        total_mid = sum(c['count'] for c in cohorts if c['income'] == 'mid')
        total_high = sum(c['count'] for c in cohorts if c['income'] == 'high')
        adopted_low = sum(c['adopted_count'] for c in cohorts if c['income'] == 'low')
        adopted_mid = sum(c['adopted_count'] for c in cohorts if c['income'] == 'mid')
        adopted_high = sum(c['adopted_count'] for c in cohorts if c['income'] == 'high')

        # City-wide adoption by ownership
        total_owner = sum(c['count'] for c in cohorts if c['ownership'] == 'owner')
        total_renter = sum(c['count'] for c in cohorts if c['ownership'] == 'private_renter')
        total_social = sum(c['count'] for c in cohorts if c['ownership'] == 'social_housing')
        adopted_owner = sum(c['adopted_count'] for c in cohorts if c['ownership'] == 'owner')
        adopted_renter = sum(c['adopted_count'] for c in cohorts if c['ownership'] == 'private_renter')
        adopted_social = sum(c['adopted_count'] for c in cohorts if c['ownership'] == 'social_housing')

        # Dwelling-level view (reporting only; see DWELLING_FACTORS_CSV)
        dwellings_total = sum(c['count'] * c['dw_per_bldg'] for c in cohorts)
        dwellings_adopted = sum(c['adopted_count'] * c['dw_per_bldg'] for c in cohorts)

        # Discomfort by income group + comfort poverty (reporting only).
        # Per income class: total residual degree-hours, dwellings, and
        # dwellings enduring more than COMFORT_KH_THRESHOLD - the equity
        # counterpart of the optimization's residual_kh_<seg> /
        # households_above_300kh_pct.
        kh_by_inc = {'low': 0.0, 'mid': 0.0, 'high': 0.0}
        dw_by_inc = {'low': 0.0, 'mid': 0.0, 'high': 0.0}
        above_by_inc = {'low': 0.0, 'mid': 0.0, 'high': 0.0}
        electricity_kwh = 0.0
        for c in cohorts:
            hd_c = get_hot_days(zsp_data[c['zsp_id']]['hot_days_proj'], year)
            f = c['dw_per_bldg']
            inc = c['income']
            dw_by_inc[inc] += c['count'] * f
            # non-cooled dwellings
            kh_nc = cohort_unmet_kh(hd_c, c['btype'], c['archetype'], year,
                                    newbuild=bool(c.get('newbuild')),
                                    passive_active=(POLICY_TRACTS is None
                                    or policy_active(c['zsp_id'], year)))
            dw_nc = (c['count'] - c['adopted_count']) * f
            kh_by_inc[inc] += dw_nc * kh_nc
            if kh_nc > COMFORT_KH_THRESHOLD:
                above_by_inc[inc] += dw_nc
            # adopters: portables keep a residual, fixed installs ~0
            n_port = sum(tc.get('portable_ac', 0)
                         for tc in c['adoptions_by_year'].values()) * f
            n_fix = c['adopted_count'] * f - n_port
            kh_by_inc[inc] += cohort_adopter_kh(hd_c, c['btype'], c['archetype'],
                                                n_port, n_fix)
            # cooling electricity: building counts by technology; demand
            # stays per building inside cohort_electricity_kwh (finding 18)
            tech_units = {}
            for tc in c['adoptions_by_year'].values():
                for tech, n in tc.items():
                    tech_units[tech] = tech_units.get(tech, 0) + n
            electricity_kwh += cohort_electricity_kwh(
                hd_c, c['btype'], c['archetype'], year, tech_units,
                newbuild=bool(c.get('newbuild')),
                passive_active=(POLICY_TRACTS is None
                                or policy_active(c['zsp_id'], year)))

            sets = _load_discomfort_curves()
            key = (c['btype'] if c['btype'] in ('MFH_small', 'MFH_large') else 'SFH',
                   _ARCH_AGE.get(c['archetype'].split('_', 1)[1]))
            if sets['unmet'] is not None and key in sets['unmet']:
                xs, _yf, yh = sets['unmet'][key]
                if _interp_extrap(hd_c, xs, yh) > COMFORT_KH_THRESHOLD:
                    above_by_inc[inc] += n_port

        results_yearly.append({
            'year': year,
            'total_buildings': total_buildings,
            'adopted': total_adopted,
            'adoption_rate': overall_rate,
            'dwellings_total': round(dwellings_total),
            'dwellings_adopted': round(dwellings_adopted),
            'dwelling_adoption_rate': (dwellings_adopted / dwellings_total
                                       if dwellings_total > 0 else 0),
            'new_adoptions': new_adoptions,
            'expirations': expired,        # true exits only (non-repurchased)
            'repurchases': repurchased,    # like-for-like replacements at end-of-life
            # New construction (0 before NEW_BUILD_START / with flag off)
            'newbuild_added': nb_added,            # buildings entering the stock
            'newbuild_preinstalled': nb_preinstalled,  # of which already cooled
            # Income migration: buildings relabelled low -> mid/high (SSP2)
            'income_migrated': inc_migrated,
            # Citywide unmet cooling need (Kh x dwellings; see zsp col)
            'unmet_kh_total': sum(r['unmet_kh'] for r in results_zsp
                                  if r['year'] == year),
            # Residual discomfort per household by income group, and the
            # share of dwellings above COMFORT_KH_THRESHOLD (comfort poverty)
            'residual_kh_low': round(kh_by_inc['low'] / dw_by_inc['low'], 1)
                               if dw_by_inc['low'] else 0.0,
            'residual_kh_mid': round(kh_by_inc['mid'] / dw_by_inc['mid'], 1)
                               if dw_by_inc['mid'] else 0.0,
            'residual_kh_high': round(kh_by_inc['high'] / dw_by_inc['high'], 1)
                                if dw_by_inc['high'] else 0.0,
            'above_300kh_pct': round(100 * sum(above_by_inc.values())
                                     / sum(dw_by_inc.values()), 2)
                               if sum(dw_by_inc.values()) else 0.0,
            'above_300kh_pct_low': round(100 * above_by_inc['low']
                                         / dw_by_inc['low'], 2)
                                   if dw_by_inc['low'] else 0.0,
            'above_300kh_pct_mid': round(100 * above_by_inc['mid']
                                         / dw_by_inc['mid'], 2)
                                   if dw_by_inc['mid'] else 0.0,
            'above_300kh_pct_high': round(100 * above_by_inc['high']
                                          / dw_by_inc['high'], 2)
                                    if dw_by_inc['high'] else 0.0,
            # Cooling electricity (reporting only; COPs from the
            # optimization model, portables serve one room)
            'electricity_gwh': round(electricity_kwh / 1e6, 3),
            'electricity_kwh_per_dwelling': round(
                electricity_kwh / dwellings_total, 1) if dwellings_total else 0.0,
            # By income
            'adoption_rate_low': adopted_low / total_low if total_low > 0 else 0,
            'adoption_rate_mid': adopted_mid / total_mid if total_mid > 0 else 0,
            'adoption_rate_high': adopted_high / total_high if total_high > 0 else 0,
            # By ownership
            'adoption_rate_owner': adopted_owner / total_owner if total_owner > 0 else 0,
            'adoption_rate_renter': adopted_renter / total_renter if total_renter > 0 else 0,
            'adoption_rate_social': adopted_social / total_social if total_social > 0 else 0,
            # Hindcast anchors (observed household=dwelling shares) + residual
            # vs the DWELLING rate (calibration target since round 8)
            'observed_rate': OBSERVED_ADOPTION.get(year),
            'residual_pp': (100 * (dwellings_adopted / dwellings_total
                                   - OBSERVED_ADOPTION[year])
                            if year in OBSERVED_ADOPTION and dwellings_total > 0
                            else None),
        })

        # Technology stock and purchases by income x ownership (long format,
        # written to sim_tech_results.csv). units_stock = currently installed
        # (alive) units; bought_this_year = units installed this year
        # (first-time adoptions + repurchases together).
        tech_agg = {}
        for c in cohorts:
            f = c['dw_per_bldg']
            for install_year, tech_counts in c['adoptions_by_year'].items():
                for tech, n in tech_counts.items():
                    key = (c['income'], c['ownership'], tech)
                    stock, bought, dw_stock, dw_bought = tech_agg.get(key, (0, 0, 0.0, 0.0))
                    new = n if install_year == year else 0
                    tech_agg[key] = (stock + n, bought + new,
                                     dw_stock + n * f, dw_bought + new * f)
        for (inc, own, tech), (stock, bought, dw_stock, dw_bought) in sorted(tech_agg.items()):
            results_tech.append({
                'year': year, 'income': inc, 'ownership': own, 'tech': tech,
                'units_stock': stock, 'bought_this_year': bought,
                'dwelling_units': round(dw_stock),
                'dwelling_bought': round(dw_bought),
            })

        # Adoption by archetype x income (buildings and dwellings) - the
        # segment breakdown the optimization reports per archetype/segment
        arch_agg = {}
        for c in cohorts:
            f = c['dw_per_bldg']
            key = (c['archetype'], c['income'])
            b, a, dw, dwa = arch_agg.get(key, (0, 0, 0.0, 0.0))
            arch_agg[key] = (b + c['count'], a + c['adopted_count'],
                             dw + c['count'] * f, dwa + c['adopted_count'] * f)
        for (arch, inc), (b, a, dw, dwa) in sorted(arch_agg.items()):
            results_arch.append({
                'year': year, 'archetype': arch, 'income': inc,
                'buildings': b, 'adopted': a,
                'adoption_pct_buildings': round(100 * a / b, 2) if b else 0.0,
                'dwellings': round(dw), 'dwellings_adopted': round(dwa),
                'adoption_pct_dwellings': round(100 * dwa / dw, 2) if dw else 0.0,
            })

        line = (f"{year}: {overall_rate:.1%} ({total_adopted}/{total_buildings})"
                f" | +{new_adoptions} new | ~{repurchased} replaced | -{expired} exits")
        if nb_added:
            line += f" | +{nb_added} built ({nb_preinstalled} pre-cooled)"
        if inc_migrated:
            line += f" | {inc_migrated} rose in income"
        if year in OBSERVED_ADOPTION:
            line += (f" | OBSERVED {OBSERVED_ADOPTION[year]:.1%}"
                     f" (residual {100*(overall_rate - OBSERVED_ADOPTION[year]):+.1f}pp)")
        if poisson_clipped:
            line += f" | {poisson_clipped} draws clipped"
        print(line)

    # Convert to DataFrames
    df_zsp = pd.DataFrame(results_zsp)
    df_yearly = pd.DataFrame(results_yearly)
    df_tech = pd.DataFrame(results_tech)
    df_arch = pd.DataFrame(results_arch)

    return df_zsp, df_yearly, df_tech, cohorts, gdf, df_arch


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    import os
    from datetime import date

    # =========================
    # CONFIGURATION
    # =========================
    new_run = True       # True = new dated folder, False = overwrite latest folder
    increment_run = True # True = create run1, run2 etc if same day, False = overwrite same day
    test_mode = False     # True = 10 ZSPs, False = full Vienna

    # =========================
    # OUTPUT FOLDER LOGIC
    # =========================
    base_output_dir = Path(__file__).parent / 'output' / 'run_in'
    os.makedirs(base_output_dir, exist_ok=True)
    today = date.today().isoformat()

    if new_run:
        if increment_run:
            # Find existing runs for today and increment
            existing_today = sorted([f for f in base_output_dir.iterdir()
                                     if f.is_dir() and f.name.startswith(today)])
            if existing_today:
                # Get highest run number
                last_folder = existing_today[-1].name
                if '-run' in last_folder:
                    run_num = int(last_folder.split('-run')[-1]) + 1
                else:
                    run_num = 2  # First was just date, next is run2
                output_dir = base_output_dir / f"{today}-run{run_num}"
            else:
                output_dir = base_output_dir / today
        else:
            # Overwrite today's folder (find latest today or create new)
            existing_today = sorted([f for f in base_output_dir.iterdir()
                                     if f.is_dir() and f.name.startswith(today)])
            if existing_today:
                output_dir = existing_today[-1]
            else:
                output_dir = base_output_dir / today
    else:
        # Find latest existing folder or use today's date
        existing_folders = sorted([f for f in base_output_dir.iterdir() if f.is_dir()])
        if existing_folders:
            output_dir = existing_folders[-1]
        else:
            output_dir = base_output_dir / today

    os.makedirs(output_dir, exist_ok=True)
    print(f"Output folder: {output_dir}")

    # Run test simulation
    df_zsp, df_yearly, df_tech, cohorts, gdf, df_arch = run_simulation(
        test_mode=test_mode,
        n_zsps=10,
        seed=42
    )

    # Save CSV results
    df_zsp.to_csv(output_dir / 'sim_zsp_results.csv', index=False)
    df_yearly.to_csv(output_dir / 'sim_yearly_results.csv', index=False)
    df_tech.to_csv(output_dir / 'sim_tech_results.csv', index=False)
    df_arch.to_csv(output_dir / 'sim_archetype_results.csv', index=False)

    # Save GeoPackage for QGIS visualization - combined file with only simulation results
    result_cols = ['year', 'zsp_id', 'district_id', 'adoption_rate',
                   'dwellings_adopted', 'dwellings_total', 'unmet_kh',
                   'stock_portable_ac', 'stock_split_ac',
                   'stock_heat_pump', 'stock_central_cooling',
                   'low_income_adoption', 'renter_adoption', 'pct_low_income', 'hot_days']
    gdf_results = gdf[['ZGEB_ID', 'geometry']].merge(
        df_zsp[result_cols],
        left_on='ZGEB_ID',
        right_on='zsp_id',
        how='inner'
    )
    gdf_results = gdf_results.drop(columns=['ZGEB_ID'])  # Remove duplicate ID column
    gdf_results.to_file(output_dir / 'sim_results.gpkg', driver='GPKG')

    print(f"\n=== Final Results ({END_YEAR}) ===")
    final = df_yearly[df_yearly['year'] == END_YEAR].iloc[0]
    print(f"Dwelling adoption: {final['dwelling_adoption_rate']:.1%} "
          f"(building rate: {final['adoption_rate']:.1%})")

    anchored = df_yearly[df_yearly['observed_rate'].notna()]
    if len(anchored):
        print("\nHindcast vs observed anchors (dwelling rate):")
        for _, r in anchored.iterrows():
            print(f"  {int(r['year'])}: model {r['dwelling_adoption_rate']:.1%} "
                  f"vs observed {r['observed_rate']:.1%} "
                  f"(residual {r['residual_pp']:+.1f}pp)")

    print(f"\nResults saved to: {output_dir}")
    print("  - sim_zsp_results.csv")
    print("  - sim_yearly_results.csv")
    print("  - sim_tech_results.csv (tech x income x ownership per year)")
    print("  - sim_results.gpkg (all years, filter by 'year' column in QGIS)")
