# Learn and reproduce the Texas heatwave cooling study

This repository explains how weather and equipment ratings become the electricity, water and cost results in **Assessing Heatwave Impacts on Data Center Cooling Performance in Texas**, by Alaa Selim and Puja Das.

Start with the Python example or the [teaching notebook](notebooks/01_reproduce_paper.ipynb). Each calculation uses the published study data and shows where its result comes from. You can also [browse the original model and calculation code](study_source/README.md) directly on GitHub.

## 1. Get the code

Choose **Code → Download ZIP** on this page and extract it, or use Git:

```sh
git clone https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion.git
cd heatwave-datacenter-cooling-companion
```

Open a terminal in that folder. On Windows, use a short location such as `C:\heatwave` if you plan to run the physical simulations later.

## 2. Set up Python

Use Python 3.12. These Windows PowerShell commands create a separate environment and install the two packages used by the learning example:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe` in the commands below. The Python calculation walkthrough is separate from the native model, which was tested on Windows.

## 3. Run the worked example

```powershell
.\.venv\Scripts\python.exe run_study.py results
```

The first run downloads the complete paper data and source, about 102 MB, into `.study/`. Later runs reuse that copy. The helper checks the files automatically; you do not need to copy or interpret long verification codes.

The example walks through the manufacturer check, historical comparison, basin water balance, interval electricity costs and calibration sensitivity. It prints readable tables and saves them in `outputs/learning_results.json`. It recalculates results from saved model outputs; it does not run a new plant simulation.

For example, the Houston August 2019 calculation gives about **3.75 MWh more cooling electricity** but **$1,399 less recorded-price exposure**. The code shows how the timing of electricity use explains that result.

## 4. Follow the calculations in a notebook

Read [the notebook on GitHub](notebooks/01_reproduce_paper.ipynb), or run its cells yourself:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-notebook.txt
.\.venv\Scripts\python.exe -m jupyterlab notebooks/01_reproduce_paper.ipynb
```

In JupyterLab, select **Run → Run All Cells**. The notebook defines the quantities, shows the formulas and checks the calculated values. It contains eight short code cells, with explanations between them.

To run the larger saved-table checks without opening Jupyter:

```powershell
.\.venv\Scripts\python.exe run_study.py check
```

Look for **Finished check**. Reports and logs are saved in `outputs/`.

## 5. Continue from calculations to simulations

Follow [the complete step-by-step workflow](docs/WORKFLOW.md) to rebuild the original executed notebook, reproduce the paper PDFs, or compile and run the physical model with OpenModelica. Those stages need additional tools; the first example does not.

| I want to… | Start here |
| --- | --- |
| Understand each calculation | [Teaching notebook](notebooks/01_reproduce_paper.ipynb) |
| Read a small runnable Python example | [Worked results](examples/paper_results.py) |
| See how the plant, water balance and prices connect | [Model guide](docs/MODEL_GUIDE.md) |
| Inspect the original source on GitHub | [Source reading guide](study_source/README.md) |
| Run further checks, figures or simulations | [Full workflow](docs/WORKFLOW.md) |
| Resolve setup problems or use a downloaded package offline | [Setup help](docs/SETUP_HELP.md) |

The model holds server heat at 60 MW. Its results describe cooling-plant electricity, makeup water and exposure to recorded wholesale prices. They are model comparisons, rather than measured facility performance or a contracted electricity bill. A known temperature-table boundary stop remains visible in the example. The full public sensitivity replay is provided but has not been run end to end; the workflow explains the completed execution coverage.

[Read the six-page paper](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-polish-v4/heatwave_cooling_polish_v4.pdf) · [Paper, notes, Overleaf source and complete study package](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/tag/rigor-v1-polish-v4)

Original study code is MIT licensed. See [license scope](LICENSE_SCOPE.txt) and [third-party notices](THIRD_PARTY_NOTICES.md). Optional file-integrity details are in [verification](docs/VERIFICATION.md).
