# Cooling uptake in the Viennese residential stock

Two models of the adoption of active cooling in a city building stock, built for
the paper *The gap between cost optimal and behavioural uptake of residential
cooling in Vienna*.

- **Normative model**, a linear program that finds the least cost pathway of
  cooling adoption, with the heat occupants endure priced at a willingness to
  pay that varies with income.
- **Explorative model**, an agent based model of the household purchase
  decision following the Theory of Planned Behaviour, resolved to census tracts,
  income classes and tenure.

Both read the same building physics, the same technology costs and the same
climate projections, so the distance between their pathways measures the
barriers to adoption rather than a difference in assumptions.

## Installation

```
git clone <this repository>
cd cooling-uptake-model
pip install -r requirements.txt
```

The optimization needs a linear solver. GLPK was used for the published runs and
is installed separately, for example `conda install -c conda-forge glpk`.

## Input data

The register data behind the Vienna results was provided for scientific use and
cannot be redistributed. The repository therefore ships the building physics
tables and documents the structure of everything else in
[`docs/INPUT_SCHEMA.md`](docs/INPUT_SCHEMA.md).

To run the model before you have real data:

```
python tools/make_synthetic_inputs.py
```

This writes synthetic input files with the correct structure and plausible
magnitudes. The output is not Vienna and does not reproduce the published
results. Replace the files with your own data following the schema to get
results for a real city.

## Running

```
# Explorative model, 15 seeds under the moderate climate scenario
python simulation/run_ensemble.py

# The same under the high emission scenario
python simulation/run_ensemble_rcp85.py

# Policy scenarios, 5 seeds each
python simulation/run_policies.py

# Normative model
python optimization/main.py
```

Each runner writes to `simulation/output/` or `optimization/output/`. The
figures of the paper are then produced with the scripts in
`simulation/plots/`, which read those directories and write to `figures/`.

## Calibration

The explorative model has two fitted parameters, the rate at which a willing
household completes a purchase and the share already equipped in the first year.
They are fitted to the observed ownership series, four points for Austria
between 2012 and 2024, and everything else is set from the literature or stated
as an assumption.

```
python simulation/calibration/sweep_r23.py
```

Anyone applying the model to another city has to refit these two parameters to
their own observed uptake. The constants in `simulation/simulation_zsp.py` are
specific to Austria.

## Layout

```
simulation/
  simulation_zsp.py        the agent based model
  scenario_params.py       scenario definitions
  run_ensemble.py          reference ensemble, moderate climate
  run_ensemble_rcp85.py    the same, high emission climate
  run_policies.py          the policy scenarios
  calibration/             the calibration sweep
  data/                    building physics tables from the thermal model
  plots/                   the figure scripts of the paper
optimization/
  main.py                  entry point of the linear program
  model/                   objective, constraints and the solver interface
  data/                    archetypes, income segments, technologies, comfort
  learning_curve.py        endogenous learning by fixed point iteration
  plots/                   figures of the optimization results
tools/
  make_synthetic_inputs.py synthetic stand in for the restricted data
docs/
  INPUT_SCHEMA.md          structure of every input file
```

## Citation

See `CITATION.cff`.

## Licence

MIT, see `LICENSE`.
