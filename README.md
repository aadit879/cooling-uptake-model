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
git clone https://github.com/aadit879/cooling-uptake-model.git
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

Everything runs through one entry point.

```
python run.py adoption                  household adoption, moderate climate
python run.py adoption --climate hot     the same under high emissions
python run.py policies                   the seven policy scenarios
python run.py optimum                    the least cost pathway
python run.py range                      the spread the model can produce
python run.py calibrate                  refit the two fitted parameters
python run.py figures                    the figures of the paper
```

`--seeds` sets how many random seeds each configuration is run with, 15 for the
adoption runs and 5 for the policies by default. `optimum` also takes
`--passive none|low|high` for the passive measure package.

Results go to `results/`, figures to `figures/`. Completed work is skipped, so
a run can be stopped and resumed.

## Calibration

The behavioural model has two fitted parameters, the rate at which a willing
household completes a purchase and the share already equipped in the first
year. They are fitted to the observed ownership series, four points for Austria
between 2012 and 2024. Everything else is set from the literature or stated as
an assumption.

Anyone applying the model to another city has to refit these two to their own
observed uptake with `python run.py calibrate`. The ownership series itself is
in `simulation/adoption_model.py` and is specific to Austria.

## Layout

```
run.py                     the only entry point
simulation/
  adoption_model.py        the behavioural model
  scenario_params.py       scenario definitions
  behavioural_range.py     the 25 setting grid behind the range
  calibration/             fitting the two fitted parameters
  data/                    building physics tables, and the tract data reader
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
results/                   model output, created on the first run
figures/                   figures, created by run.py figures
```

## Citation

See `CITATION.cff`.

## Licence

MIT, see `LICENSE`.
