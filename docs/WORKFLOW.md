# Reproduce the study step by step

Run these commands from the downloaded GitHub repository. Start with the short Python examples, then use the full notebook and optional simulation route. You do not need a simulation compiler to understand or check the published calculations.

The helper commands download the complete published study into `.study/` when it is first needed. They leave its inputs unchanged and put new results in `outputs/`. Downloading the package can take a few minutes; it is about 102 MB.

## 1. Set up Python

Use Python 3.12. On Windows PowerShell, create a separate environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use `.\.venv\Scripts\python.exe` instead of `python` below if you have not activated that environment. On macOS or Linux the environment's Python is `.venv/bin/python`. The native simulation route has been tested on Windows; other native platforms remain untested.

## 2. See the study's results

```powershell
python run_study.py results
```

This is the simplest starting point. It reads the published results and explains the comparisons without running the physical model again. Read [the model guide](MODEL_GUIDE.md) alongside the output to see where the numbers come from.

The main comparison holds server heat at 60 MW. For each model, city and event, the event total is compared with the mean of separately simulated historical totals:

```python
effect_percent = 100 * (event_total - historical_mean) / historical_mean
```

Both totals must describe the same resource in the same unit. Electricity uses MWh, water uses m³, and recorded-price exposure uses USD. A positive result means more of that resource during the event, relative to this reference.

## 3. Check the calculations yourself

```powershell
python run_study.py check
```

This independently checks the saved historical comparisons, cooling components, water balance, price accounting and manufacturer rating comparisons. It should finish successfully and write reports under `outputs/`. It does not launch a physical simulation.

| File under `outputs/` | What it explains |
|---|---|
| `results/cached_reproduction.json` | Whether the saved plant totals reproduce the differences and balances |
| `results/catalog_fit_check.json` | The two chiller fits and held-out rating errors |
| `public_workflow_cached.json` | Which check steps completed |
| `logs/` | Detailed output to read when a step fails |

The reports contain technical file identifiers for verification. You do not need to recognize or type those identifiers to run the study.

## 4. Follow and rerun the notebook

Start with the repository's `notebooks/01_reproduce_paper.ipynb`. It introduces the calculations in a teaching order. The complete package also includes the longer, already executed notebook at `.study/notebooks/paper_walkthrough.ipynb`, covering equipment fits, historical comparison, sensitivity, water accounting and price timing.

To execute its seven code cells with Python and save a fresh copy:

```powershell
python run_study.py notebook
```

This writes `outputs/paper_walkthrough.ipynb` and `outputs/notebook_validation.json`. The report should contain `all_passed: true` and `executed_code_cells: 7`. The command executes the cells with standard Python; it does not require a Jupyter server.

For interactive learning in JupyterLab, install the optional notebook packages:

```powershell
python -m pip install -r requirements-notebook.txt
python -m jupyterlab notebooks/01_reproduce_paper.ipynb
```

The teaching notebook prepares its data location for you. For the original longer notebook, open the copy inside `.study/notebooks/` so it can find its data automatically. If you instead open the regenerated copy in `outputs/`, select the complete study folder as described in its first cell. A notebook cell that reads saved results does not itself rerun the Modelica plant.

## 5. Learn which code produced each result

Read [the model guide](MODEL_GUIDE.md), then browse `study_source/`. These are copies of selected original source files for reading on GitHub. The runnable package is under `.study/`, where the complete source tree and its data stay together.

For one example, open `.study/extensions/rigor_revision_v1/results/baseline_case_diagnostics.csv`. Pick a model, city and event. Average its historical cooling-electricity totals and compare that mean with its event total using the formula in step 2. The notebook checks the reconstructed value against `baseline_pair_diagnostics.csv`.

This is different from averaging year-specific percentages. It is also different from running the plant once with averaged weather. The notebook shows why reference construction matters.

## 6. Rebuild the paper and figures

Install the extra paper packages and Tectonic before this step. Replace the example executable path with your installed Tectonic path:

```powershell
python -m pip install -r requirements-paper.txt
python run_study.py figures --tectonic 'C:\path\to\tectonic.exe'
```

The command first lets Tectonic obtain its standard fonts and TeX resources using temporary copies in `outputs/tex_setup/`. That setup needs internet access on the first run. It then rebuilds the paper from the saved publication tables: it generates the numeric text, rebuilds the added calibration plot, and reuses the earlier checked figure files. It writes `outputs/paper/main.pdf` and `outputs/paper/model_details.pdf`. The conference paper should have six pages and the notes fourteen pages. This stage does not rerun the physical model.

The main LaTeX entry point is `.study/paper/main.tex`, which includes `paper_revision.tex`. Use the small Overleaf ZIP from Releases if you only want to edit or compile the manuscript.

## 7. Compile and run the physical model

The native route has been tested on 64-bit Windows with OpenModelica 1.27.1, Modelica 4.1.0 and Buildings 14.0.0. Install the compiler and Modelica library first. Download the required Buildings library with:

```powershell
python .study/code/retrieve_buildings.py --output dependencies
```

Set the compiler path and locate the downloaded Buildings package. Use a short output path for native runs:

```powershell
$compiler = 'C:\Program Files\OpenModelica1.27.1-64bit'
$buildings = (Get-ChildItem dependencies/Buildings14 -Filter package.mo -Recurse |
    Where-Object { $_.Directory.Name -like 'Buildings*' } |
    Select-Object -First 1).FullName
$runs = "$env:USERPROFILE\HeatwaveRuns"
python run_study.py simulate --output $runs --openmodelica-home $compiler --buildings-package $buildings
```

This compiles the public source, runs short implementation checks, executes the baseline cases, and checks the resulting totals and balances. It can take much longer than the saved-results checks. The baseline has 452 model runs, including numerical refinements. They are not 452 independent heatwaves. Read the output folder's `logs/` if a step fails.

After the baseline completes, run the selected sensitivity study with the same paths:

```powershell
python run_study.py sensitivity --output $runs --openmodelica-home $compiler --buildings-package $buildings
```

The complete public sensitivity replay is provided as a command but has not been executed end to end. Completed author-run evidence and the completed public-source baseline replay are included separately. Do not treat the presence of a replay command as proof that every replay has completed.

One retained historical run reaches the manufacturer's temperature-table boundary. Its paired mean remains unavailable. A failed year must not be removed, replaced by zero or silently replaced by a different run.

## 8. Make a change as a new experiment

Keep the published package unchanged. Copy it to a separate folder, record the new parameter value, and use `--study PATH` to select that copy. Compare each new event run with historical runs that use the same setting. Changing only the event setting would mix a weather effect with a control change.

Keep new outputs separate with `--output PATH`. Read each command's `--help` before changing native settings. Begin with the results, checks and notebook: they explain what the numbers mean before the more expensive simulation runs.

The learning example reads the published result tables. Editing a model file does not change those tables. A new experiment needs explicit case or parameter changes, new native runs and postprocessing of their outputs. The paper's equivalence checks compare against the published experiment, so a deliberate model change also needs separately stated expectations; a failed equality check is not a reason to substitute the old results.

