# Input data

The model reads five groups of input. Two are shipped with this repository,
three have to be supplied by the user. Every path below is relative to the
repository root.

Run `python tools/make_synthetic_inputs.py` to generate a synthetic stand in for
the three user supplied groups, so the whole chain runs before any real data is
available. The synthetic files have the correct structure and plausible
magnitudes, but they are not Vienna and the results they produce are not the
results in the paper.

---

## 1. Building physics tables (shipped)

`simulation/data/*.csv`

Output of the five resistance one capacitance thermal model (ISO 13790) for
every archetype and every number of hot days. Regenerating these requires the
thermal model, which is not part of this repository.

| File | Columns | Unit |
|---|---|---|
| `discomfort_5rc.csv` | `climate_point, hot_days, btype, age, kh` | degree hours above 26 C indoors per year |
| `discomfort_5rc_passive_low.csv` | same | same, with the low passive package |
| `discomfort_5rc_passive_high.csv` | same | same, with the high passive package |
| `discomfort_5rc_unmet.csv` | `climate_point, hot_days, btype, age, capacity, kh` | residual degree hours at a partial system size |
| `cooling_demand_5rc.csv` | `climate_point, hot_days, btype, age, kwh` | delivered cooling energy per building and year |
| `cooling_demand_5rc_passive_low.csv` | same | same, low package |
| `cooling_demand_5rc_passive_high.csv` | same | same, high package |
| `hot_days_observed_vienna.csv` | `year, hot_days` | days above 30 C, station record |

`btype` is one of `SFH`, `MFH_small`, `MFH_large`. `age` is a construction
period label. `capacity` is the installed share of the peak load, one of
0.25, 0.5, 0.75, 1.0.

## 2. Observed ownership series (shipped, in code)

The four calibration points are hardcoded in `simulation/adoption_model.py`:
1.8 % in 2012, 5.3 % in 2020, 7.8 % in 2022 and 10.0 % in 2024, from the
Austrian Mikrozensus. Replace them with the equivalent series for your own
region before recalibrating.

---

## 3. Building stock by census tract (user supplied)

`Geodaten/processed_files/tract_model_input.csv`

One row per census tract.

| Column | Meaning | Unit |
|---|---|---|
| `ZGEB_ID` | Tract identifier, string | |
| `BEZ_ID` | District identifier | |
| `POP_TOT19` | Residents | count |
| `pN_NetIncLow_19` | Share of households in the low income class | 0 to 1 |
| `HD_Hist_2019` | Hot days in the reference year | days |
| `HD_RCP45_2030`, `HD_RCP45_2050` | Projected hot days, moderate scenario | days |
| `HD_RCP85_2030`, `HD_RCP85_2050` | Projected hot days, high scenario | days |
| `SFH`, `MFH_small`, `MFH_large` | Residential buildings by type | count |
| `mixed_res`, `non_res`, `other` | Remaining buildings | count |
| `total_res`, `total_non_res`, `total_buildings` | Totals | count |

In the paper this comes from the Vienna building model (MA20) overlaid with the
land use map, and the income and hot day columns from Friesenecker et al. (2025).

## 4. Dwellings per building (user supplied)

`Geodaten/processed_files/dwelling_factors.csv`

| Column | Meaning |
|---|---|
| `ZGEB_ID` | Tract identifier |
| `btype` | `SFH`, `MFH_small` or `MFH_large` |
| `n_buildings` | Buildings of that type in the tract |
| `dwellings` | Dwellings in them |
| `dw_per_building` | `dwellings / n_buildings` |

`Data/MA37/derived_dwelling_factors.csv` and
`Data/MA37/derived_age_shares_tract.csv` carry the same identifier and give the
dwelling factors and the construction period shares per tract. Both are optional,
the model falls back to citywide values when they are absent.

## 5. Tract attributes, the main model input (user supplied)

`Data/Socio_economic data/vienna_zsp_merged.gpkg`

One polygon per census tract. The geometry is used to find neighbouring tracts,
which is what carries the social influence between them.

| Column | Meaning | Unit |
|---|---|---|
| `ZGEB_ID` | Tract identifier, string | |
| `BEZ_ID` | District identifier | |
| `POP_TOT19` | Residents | count |
| `pN_NetIncLow_19` | Households in the low income class | percent |
| `pAGE19_65ymore` | Residents aged 65 and over | percent |
| `HD_Hist_2019` | Hot days in the reference year | days |
| `HD_RCP45_2030`, `HD_RCP45_2050` | Projected hot days, moderate scenario | days |
| `HD_RCP85_2030`, `HD_RCP85_2050` | Projected hot days, high scenario | days |
| `pN_NetIncLow_30_SSP2`, `_40_`, `_50_` | Projected low income share under SSP2 | percent |

Tracts with no value for the income share or the hot days are skipped, which is
how parks, industrial land and water are excluded.

## 6. Tenure, income and heat risk (user supplied)

| File | Content |
|---|---|
| `Data/Socio_economic data/140926/Data_4_aadit_Income_140926.xlsx` | Income class shares per tract, columns `ZGEB_ID`, `share_low`, `share_mid`, `share_high`. Optional, the model otherwise derives the three shares from the low income share in the geopackage. |
| `Data/Socio_economic data/140926/Data_4_aadit_Housing_140926.xlsx` | Dwelling tenure per tract in percent, columns `id`, `pDWE_OWNH_21`, `pDWE_OWND_21`, `pDWE_PRIV_RENT_21`, `pDWE_GEM_RENT_21`, `pDWE_LPHA_RENT_21`, `pDWE_OTH_LEG`. Optional, the model falls back to the citywide tenure table. |
| `Data/Socio_economic data/heat_risk.gpkg`, with `ZGEB_ID` and `HRI_Ave_RC` | Tract geometry and heat risk class 1 to 5. Needed only by the targeted programme and the spatial figures. Point `HEAT_RISK_FILE` at another location to override it. |

---

## Optimization inputs (user supplied)

| File | Content |
|---|---|
| `5RC/Cooling/projects/AUT_2020_cooling/input/OperationScenario_Component_Building.csv` | Archetype thermal properties and building counts |
| `5RC/Cooling/projects/AUT_2020_cooling/output_<region>/<model>_<period>/cooling_summary.csv` | Peak load, cooling energy and residual degree hours per archetype, with cooling |
| `5RC/Cooling/projects/AUT_2020_Nocooling/output_<region>/<model>_<period>/cooling_summary.csv` | The same without cooling |

`<period>` is `present`, `2050` or `2080`. `<model>` is the climate model label.
