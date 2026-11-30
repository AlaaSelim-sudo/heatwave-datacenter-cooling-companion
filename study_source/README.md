# Read the study code

These are selected original source files from the published paper package. They make the model and calculations visible on GitHub. Start with the [main walkthrough](../README.md) to install the requirements, obtain the complete study and run the learning example or notebook.

The files here are reading copies. They preserve the published code exactly. Native simulation also needs the weather inputs, equipment tables, supporting scripts and external libraries in the complete package, which the setup helper downloads into `.study/`. Use that complete tree for execution rather than running a partly copied model from this folder.

## Follow the calculation

| Step | Open this source | What it does |
| --- | --- | --- |
| 1. See the workflow | [reproduce.py](reproduce.py) | Connects the saved-result checks, native simulation, notebook and paper-building stages. |
| 2. Check the equipment curve | [recheck_catalog_fits.py](code/recheck_catalog_fits.py) | Fits Carnot effectiveness to three equipment ratings, predicts the two withheld ratings and calculates the errors. |
| 3. Inspect the cooling bank | [HeatwaveTabularChiller.mo](modelica/HeatwaveTabularChiller.mo#L5) | Interpolates the manufacturer tables, enforces the temperature limits and switches between the manufacturer and Carnot power responses. |
| 4. Trace the plant connections | [RatedBankCampus.template.mo](modelica/RatedBankCampus.template.mo) | Connects the fixed 60 MW heat input, three cooling banks, pumps, tower, water storage and controllers. The build code inserts the equipment tables into this template. |
| 5. Follow the tower and basin | [BasinTowerCore](modelica/MCSCUSWaterPhysics.mo#L883) and [EvaporativeTower](modelica/MCSCUSWaterPhysics.mo#L987) | Calculates heat rejection, evaporation, drift, blowdown, makeup supply and changing basin storage. The hydraulic adapter connects these calculations to the water loop. |
| 6. Set up the sensitivity cases | [run_revision.py](extensions/rigor_revision_v1/code/run_revision.py#L15) | Defines the four selected city-periods, fan settings, water-temperature targets and calibration comparison, then runs each event and its historical references. |
| 7. Calculate resource differences | [analyze_cached_diagnostics.py](extensions/rigor_revision_v1/analysis/analyze_cached_diagnostics.py) | Converts saved trajectories into energy and water totals, accounts for basin inventory and compares each event with the mean of its separately simulated historical years. |
| 8. Recheck the arithmetic | [reproduce_cached_tables.py](code/reproduce_cached_tables.py) | Independently checks the saved totals, historical means, percentage changes and cost identities. This step does not run the physical model. |
| 9. Connect results to the paper | [build_rigor_tables.py](analysis/build_rigor_tables.py) | Reads the result tables and generates the numerical values used by the manuscript. |
| 10. Draw the comparisons | [build_visual_assets_v2.py](analysis/build_visual_assets_v2.py) and [build_calibration_polish_v4.py](analysis/build_calibration_polish_v4.py) | Draws the quantified comparison figures from the saved results, including the added calibration plot. |

The [native build wrapper](code/public_source_build.py) shows how the complete package compiles and launches the source model. It is an advanced step after the Python walkthrough; it requires OpenModelica and the specified Buildings library.

## Which model belongs to this paper?

The active plant for the paper is `RatedBankCampus`, with a prescribed 60 MW server heat input and three cooling banks. The manufacturer-map and Carnot alternatives share this plant boundary. They compare cooling-plant electricity, external makeup water and exposure to recorded electricity prices.

`MCSCUSWaterPhysics.mo` is a larger supporting package. It retains older hall and coolant-distribution classes, but those classes are not the plant used to produce the paper's aggregate-bank results. Begin at the tower sections linked above. The [air-property functions](modelica/MCSCUSWaterPhysics.mo#L818) immediately before them show how temperature and humidity enter the tower calculations.

Some inherited source comments describe the original development stage, including the word “scaffold.” These reading copies retain those comments unchanged. The complete package's execution records distinguish the native runs that were completed from the additional replay commands that remain available.

Original study additions use the MIT license. The embedded Buildings notices and the [third-party terms](../THIRD_PARTY_NOTICES.md) still apply; see [license scope](../LICENSE_SCOPE.txt).
