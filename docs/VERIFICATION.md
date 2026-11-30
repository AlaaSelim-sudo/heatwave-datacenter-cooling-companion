# Optional verification details

The learning commands check the study download automatically. You do not need to enter a checksum or identify a commit to follow the notebook.

`resources/study_release.json` pins the paper package used by this walkthrough. `get_study.py` checks the download, its manifest and every listed file before extracting it. It also checks the files before reusing an existing `.study/` folder. This protects the link between the code example and the published paper while keeping technical identifiers out of the learning steps.

For a standalone archive check, the earlier helper remains available:

```powershell
python verify_release.py --download
```

That command checks the archive; it does not run simulations. It reports technical hashes for readers who need an audit record.

The scientific package is the published **rigor-v1-polish-v4** release. It remains unchanged. The learning scripts and eight-cell teaching notebook are a simpler interface to its data and calculations. The original seven-cell executed notebook is also retained in the complete package.

The package reports separate kinds of evidence: arithmetic reconstruction, manufacturer rating comparisons, numerical checks and native execution records. These checks do not establish field accuracy. In particular, the complete public bounded-sensitivity replay remains an available command rather than a completed end-to-end run. The [workflow guide](WORKFLOW.md) states the tested native versions and distinguishes completed work from optional replays.
