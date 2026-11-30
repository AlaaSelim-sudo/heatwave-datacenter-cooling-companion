# How the code produces the paper's results

The paper asks how a selected heat event changes a specified cooling plant's electricity, makeup water and electricity-price exposure. It holds server heat at 60 MW and compares the event with historical weather for the same dates. The source code follows that comparison from weather inputs to resource totals and then to plots.

Start with the repository's [teaching notebook](../notebooks/01_reproduce_paper.ipynb). Paths in the table below are relative to the complete package in `.study/`. Selected source files are also available under `study_source/` for reading on GitHub. The `run_study.py` commands use the complete package so its code and data stay together.

```mermaid
flowchart LR
    W[Event and historical weather] --> P[Cooling plant]
    R[Manufacturer ratings] --> P
    P --> E[Cooling electricity]
    P --> V[Makeup water and basin storage]
    E --> C[Recorded-price cost]
    T[15-minute electricity prices] --> C
    E --> D[Event versus mean historical response]
    V --> D
    C --> D
    D --> F[Paper tables and figures]
```

## Follow this reading order

| Read this file in the complete package | What to look for |
|---|---|
| `notebooks/paper_walkthrough.ipynb` | The calculations in a readable order, with saved outputs |
| `reproduce.py` | The entry points for checking results, running simulations and rebuilding the paper |
| `code/recheck_catalog_fits.py` | How the manufacturer ratings become two fitted comparisons and held-out errors |
| `modelica/HeatwaveTabularChiller.mo` | Full-load capacity and power tables, the Carnot response, and table-boundary checks |
| `modelica/RatedBankCampus.template.mo` | The three cooling banks, pumps, water loops, tower control and accumulated resource signals |
| `modelica/MCSCUSWaterPhysics.mo` | The tower and basin heat and water balances |
| `analysis/run_chiller_structure_probe.py` | How inputs and the Modelica template become executable baseline cases |
| `extensions/rigor_revision_v1/code/run_revision.py` | How the selected fan, temperature-target and calibration cases are run |
| `code/reproduce_cached_tables.py` | Independent arithmetic checks of the saved totals, paired differences and balances |
| `analysis/build_calibration_polish_v4.py` | How the added calibration figure is calculated from saved paired results |
| `code/render_public.py` | The current entry point for rebuilding the paper's text and PDFs |

The `modelica/base/` folder contains the scaffold used by the revision runner. Run the provided Python entry points rather than opening a Modelica template as though it were already a complete simulation case: the runner supplies the source tables, weather paths and experiment settings.

## 1. Read weather and electricity prices

The public weather inputs are under `extensions/same_provider_weather_v1/processed/`. `profiles.csv` lists the case identifiers, while `hourly_weather_sequences.csv` and the `profiles/` folder hold weather inputs used by the runs. The source is Open-Meteo with ERA5 selected. Temperature, moisture and pressure stay together within each historical sequence.

The price input is `extensions/broader_events_v1/processed/ercot_prices_4episode_15min.csv`. It contains recorded 15-minute ERCOT prices. An event and its historical-weather comparisons use the same event-price sequence. This isolates how different cooling electricity aligns with those prices; it does not predict how weather would change the market price itself.

The four target periods are August 2011, August 2019, July 2022 and September 2023. Applying them to Dallas, Austin and Houston gives twelve city-period cases from four events. Historical comparisons use 2006–2020, excluding the event year when it belongs to that interval.

## 2. Build the equipment response

The source rating table is `data/manufacturer/carrier_30XWP1012_gross_25knots.csv`. At each rating, input power equals cooling capacity divided by the reported cooling efficiency:

```python
unit_power_kW = cooling_capacity_kW / cooling_efficiency
```

Here `cooling_efficiency` is cooling delivered per unit of electricity, in kW/kW. The manufacturer-map model interpolates capacity and input power separately. The nominal-fitted Carnot model uses the same capacity surface but calculates power from a temperature-lift relation. Both match the same nominal rating in the main plant comparison.

The separate catalog check trains both methods on the same three condenser-inlet temperatures and checks them at the same two withheld temperatures. The common-training Carnot fit used there has a different nominal efficiency. It is a calibration sensitivity, rather than the nominal-matched main comparator. The notebook shows these labels together so they are not confused.

Ratings describe full-load equipment under stated water conditions. The code scales equivalent full-load units into three 24 MW banks and averages their duty. It does not infer an individual chiller's part-load unloading curve from the rating table.

## 3. Solve the plant and accumulate electricity

The plant supplies chilled water while rejecting heat through a condenser loop and wet cooling tower. Pumps move water, the tower fan changes speed to follow a temperature target, and stored water carries heat between time steps. Changing equipment power can therefore also change the rejected heat and tower operation.

Cooling electricity includes the unit input, both pumps and the tower fan:

```python
cooling_MWh = unit_MWh + pump_MWh + fan_MWh
```

Each quantity is accumulated energy in MWh over the same scored period. It is not a single instantaneous power reading. Server electricity and other whole-facility equipment are outside this cooling-electricity total.

## 4. Account for water withdrawal and storage

Makeup water replaces evaporation, drift droplets and blowdown drainage. Some supplied water can remain in the basin at the end of a run. The inventory correction separates withdrawal from losses:

```python
inventory_change_m3 = (final_basin_mass_kg - initial_basin_mass_kg) / 997
water_losses_m3 = makeup_withdrawal_m3 - inventory_change_m3
```

The density used by this model is 997 kg/m³. The mass terms are the final and initial stored basin mass in kg. All volume terms are in m³. The notebook checks this identity before interpreting small water differences. A near-zero negative result is a conditional model difference; it does not establish a practical water saving.

## 5. Compare an event with separately simulated historical weather

For every model, city and event, the code first averages the historical resource totals and then calculates the event difference:

```python
historical_mean = historical_totals.mean()
difference = event_total - historical_mean
effect_percent = 100 * difference / historical_mean
```

`historical_totals` contains one total per complete reference year. `event_total`, `historical_mean` and `difference` share the resource's unit: MWh for electricity, m³ for water, or USD for price exposure. `effect_percent` is the percentage change. A positive value means that the event uses more of that resource relative to the chosen historical mean.

The saved baseline inputs to this calculation are `extensions/rigor_revision_v1/results/baseline_case_diagnostics.csv` and `baseline_pair_diagnostics.csv`. The selected sensitivity results use `extensions/rigor_revision_v1/output_grid_repair_v1/results/case_metrics.csv` and `paired_effects.csv`. The published entry points select these qualified tables explicitly.

Separate comparisons use averaged weather, NOAA normals or fixed mild weather. They answer different questions. In particular, the NOAA comparison changes the station and reference construction as well as the weather values. The spread across historical years is descriptive reference variability, not a confidence interval.

## 6. Match electricity to the recorded interval prices

Electricity cost is the sum of interval energy multiplied by that interval's price:

```python
cost_usd = (interval_energy_MWh * interval_price_usd_per_MWh).sum()
```

The code applies the same price vector to the event and reference energy sequences. `cost_decomposition.csv` then separates the cost difference into an energy-amount term and a timing term. `explanatory_pair_intervals.csv` retains the aligned values behind the Houston 2019 and Dallas 2023 examples. Both files are under `extensions/rigor_revision_v1/results/`.

An event can use slightly more electricity overall but less during expensive intervals. That is why its recorded-price exposure can fall. These amounts exclude contracts, demand charges and water tariffs, so they should not be called a facility's retail operating bill.

## 7. Turn the saved values into the paper

`analysis/build_rigor_tables.py` converts saved results into the paper's numeric LaTeX values. `analysis/apply_polish_v4.py` applies the current manuscript text. `analysis/build_calibration_polish_v4.py` builds the compact calibration plot from four paired cases. Its left panel compares absolute event electricity in percent; its right panel compares the paired effects in percentage points. The two units are different and remain on separate axes.

The earlier figure sources are in `paper/images/`. Their LaTeX font setup matches the manuscript. `code/render_public.py` rebuilds the publication from these saved inputs and reports its checks. Read [the workflow](WORKFLOW.md) for the commands and output locations.

## What a successful run establishes

The checks test code consistency, balances, numerical accuracy and agreement with stated manufacturer ratings. They do not turn the model into a measured facility forecast. The paper uses an aggregate cooling plant with fixed server heat, generic hydraulic assumptions and ideal duty averaging. Field power, flow, temperature and water measurements, along with manufacturer part-load and hydraulic data, remain future work.

The original broader mixed-hall implementation is kept separate in the supporting study. Its figures must not be relabeled as results of this aggregate cooling-bank model. The public package distinguishes saved author-run evidence, completed public-source baseline replay, and the complete public sensitivity replay that remains a provided command.
