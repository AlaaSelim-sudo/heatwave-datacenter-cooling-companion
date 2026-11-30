# Heatwave impacts on data center cooling: companion package

[Download the complete versioned companion package](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/tag/rigor-v1-proofread-v3) (`rigor-v1-proofread-v3`). The ZIP contains all study source code, permitted inputs, retained scientific outputs, the executed notebook, paper/notes, manifests and reproduction commands. This repository is the access page and provides a small download/verification helper; extract the release ZIP to obtain the complete runnable tree.

**Asset:** [`heatwave_cooling_proofread_v3_public.zip`](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-proofread-v3/heatwave_cooling_proofread_v3_public.zip)  
**SHA256:** `ec590a76f9502b04bffae87fa26dc6ad09134e811f04baa8830d7bdab9aa4a92`

Separate files are available for reading and inspection:

- [Conference paper, 6 pages](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-proofread-v3/heatwave_cooling_proofread_v3.pdf)
- [Companion notes, 14 pages](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-proofread-v3/heatwave_cooling_proofread_v3_notes.pdf)
- [Executed notebook](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-proofread-v3/heatwave_cooling_proofread_v3_walkthrough.ipynb)
- [Small standalone Overleaf package](https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-proofread-v3/heatwave_cooling_overleaf_proofread_v3.zip)

The separate notebook includes its saved outputs for inspection. Running it requires the complete extracted companion package, whose data and source files it reads. The small Overleaf ZIP is for typesetting the paper; it is not a substitute for the full reproduction package.

```powershell
python verify_release.py --download
```

Alternatively download the ZIP from Releases and run `python verify_release.py --archive heatwave_cooling_proofread_v3_public.zip`. The helper verifies the archive SHA256, CRC, exact inventory and each manifest-listed file. It does not execute study code. Extract to a short folder on Windows.

Inside the extracted folder, start with `notebooks/paper_walkthrough.ipynb` and `README.md`. `python reproduce.py --stage cached --output SHORT_WRITABLE_DIRECTORY` checks retained results without native simulation; the README explains optional source-build/native commands and dependencies. The scientific version is `rigor-v1`. This proofreading revision clarifies the paper and reuses the frozen scientific inputs, results and figures.

The retained public-source baseline evidence covers 452 native cases. The complete public bounded-revision replay remains an available command and has not been executed end to end; retained author-revision evidence is separately scoped. Native tests used Windows/OpenModelica 1.27.1; other native platforms are untested. The notebook was executed with standard Python, not a Jupyter kernel. Numerical checks and manufacturer catalog comparisons do not establish field validation or a facility forecast. Cooling electricity is not whole-facility PUE, and recorded wholesale-price exposure is not a contracted electricity bill.

Original study code is MIT licensed. Read `LICENSE_SCOPE.txt` and `THIRD_PARTY_NOTICES.md`; datasets and third-party models keep their own terms. Manufacturer PDFs, private history and author-machine binaries are excluded. No DOI is asserted.

The archive manifest truthfully records `publication_state_at_packaging: prepared before upload`; public download verification is performed separately after the Release asset is uploaded.
