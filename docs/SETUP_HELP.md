# Setup help

Run commands from the repository folder that contains `run_study.py`. The teaching scripts require Python 3.12 with NumPy and pandas. JupyterLab is optional for the interactive notebook.

## Python or packages are not found

If `python` is not recognized, install Python 3.12, reopen the terminal, and check `python --version`. After creating `.venv`, use its Python for both installation and execution. On Windows that is `.\.venv\Scripts\python.exe`; on macOS or Linux it is `.venv/bin/python`. You do not need to change PowerShell's execution policy or activate the environment to use those paths.

If you see `No module named pandas` or `numpy`, run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use `requirements-notebook.txt` for JupyterLab, and `requirements-paper.txt` for the extra paper/native workflow packages. These commands install into the chosen environment.

## Download the study once, then work offline

The first results command downloads the complete published study from GitHub. If you already downloaded `heatwave_cooling_polish_v4_public.zip`, prepare it without a network request:

```powershell
.\.venv\Scripts\python.exe get_study.py --archive 'C:\path\to\heatwave_cooling_polish_v4_public.zip'
```

This checks and extracts the package into `.study/`. Choose the complete study package, rather than the small Overleaf ZIP or GitHub's Code download. The Code download contains the learning tools and selected source files; the complete study also contains the data and supporting evidence.

For a complete package already extracted elsewhere:

```powershell
.\.venv\Scripts\python.exe run_study.py results --study 'C:\path\to\extracted-study'
```

The teaching notebook uses the helper automatically. To study another complete extracted tree in that notebook, set `STUDY_PATH` in its first code cell before running the remaining cells.

## A downloaded file is missing or changed

The helper checks the published files before reuse. Keep experiments in a separate copy and write new outputs outside `.study/`. If a download was interrupted, rerun the command. If `.study/` was edited, rename that folder to preserve your work, then rerun to obtain a clean copy.

## A simulation path is too long

The native model has many generated files. Use a short repository location and a short absolute output folder, for example `$env:USERPROFILE\HeatwaveRuns` on Windows. Run `python run_study.py simulate --help` and follow the [native setup steps](WORKFLOW.md#7-compile-and-run-the-physical-model).

## Paper fonts or TeX resources are missing

Install Tectonic from its [official installation page](https://tectonic-typesetting.github.io/en-US/install.html). The figures command first builds temporary copies in `outputs/tex_setup/` so Tectonic can download its standard resources. This first setup needs internet access. It leaves the published files in `.study/` unchanged. Read `outputs/logs/tex_setup_main.log` or `tex_setup_calibration_contrast.log` if setup stops. The subsequent paper build uses the populated TeX cache.

## Background documentation

The environment commands follow the [Python virtual-environment guide](https://docs.python.org/3.12/library/venv.html). The optional notebook interface follows the [JupyterLab installation guide](https://jupyterlab.readthedocs.io/en/stable/getting_started/installation.html). The numerical package versions are the versions used by the published companion.
