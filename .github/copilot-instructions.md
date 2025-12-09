## Quick orientation

This repo contains xsuite-based tracking and analysis tools for single-bunch instability studies (FCC-ee HEB). Key places to look first:

- `code/` — main simulation code; versioned implementations live in `code/v0/` .. `code/v13/` (v13 is the latest reference implementation).
- `input_data/` — machine/beam JSONs, wake CSVs and impedance tables (e.g. `impedances_30mm/`, `heb_wake_round_cu_30.0mm.csv`).
- `results/` — where outputs are organized by target (local, bench, CRIANN cluster).
- `conda_list_xsuite.yml` and `XS.yml` — full conda environment manifests (use these to reproduce the developer environment).

Keep edits focused and discoverable: parameter changes should go to `input_data/*.json` or versioned `v*/` scripts, not to raw wake/linemap files unless you are explicitly updating data.

## What an AI coding agent should know (concise)

- Environment: this project uses a full conda environment. Use `conda env create -f conda_list_xsuite.yml` (or the `XS.yml`) and then `conda activate <env>`; the YAMLs include editable `-e git+https://.../xsuite` installs, so a working network/git client is required.
- Entrypoints: run the latest versioned driver under `code/v13/` (the README references e.g. `code/v13/main_tracking.py --input input_data/_inj90_.json`). Search `code/v*/` for `main_*.py` or `*_tracking.py` when locating drivers.
- Data flow: inputs = `input_data/*.json` + wake/impedance files → code in `code/v*/` (drivers) → HDF5/JSON outputs in `results/` and `code/*/*.h5` (many notebooks read these HDF5 files).
- HPC: `code/README.md` contains `srun` examples for interactive job shells (GPU and CPU partitions). Use those exact `srun` flags when preparing quick interactive runs on the same cluster.

## Project-specific patterns & conventions

- Versioned implementations: new algorithms or experiments are added under a new `vN/` directory. Prefer adding a new `vN/` over changing an existing version's logic.
- Notebooks: analysis and experiments are frequently done in notebooks under `code/` and `code/v*/`. Prefer creating small reproducible Python scripts (under the same `v*/`) for long-running runs and CI.
- Input-first configuration: simulations are configured using JSON files in `input_data/` (e.g. `_inj90_.json`, `_inj60_.json`). When changing runs, edit or add an input JSON and reference it from the driver.
- Data formats: HDF5 (`.h5`) and JSON are the canonical artifacts for results; wake data are CSVs under `input_data/` and `impedances_30mm/`.
- Editable xsuite deps: the conda YAML uses `-e git+https://...` installs for `xsuite` subpackages. Expect local code to be tightly coupled to those xsuite versions.

## Useful concrete examples (searchable locations)

- Recreate environment: `conda env create -f conda_list_xsuite.yml` (see `conda_list_xsuite.yml` and `XS.yml`).
- Run a simulation (example): `python code/v13/main_tracking.py --input input_data/_inj90_.json` (refer to `code/README.md` for exact driver names).
- HPC interactive shells: examples in `code/README.md`:
  - GPU interactive: `srun -p gpu_interactive -t 0-08:00 --mem 2G --gres=gpu:v100:1 --pty bash -i`
  - Large CPU interactive: `srun -p htc_interactive -t 0-08:00 --mem 100G -n 1 --cpus-per-task 64 --pty bash -i`
- Versioned README examples: look at `code/v10/README.md`, `code/v11/README.md`, `code/v13/README.md` for version-specific notes.

## Editing and PR guidance for AI agents

- Small focused PRs: when changing behavior, prefer small, versioned PRs that add a new `vN/` or update `code/test_script/` with a test driver.
- Do not overwrite raw input data files without an explicit data-change PR; instead add a new input under `input_data/` and document it in the commit message.
- Preserve notebooks: do not auto-convert or reformat long-form notebooks; add small script equivalents for reproducibility.

## Where to look when things break

- Missing deps / import errors: confirm the conda env installed the editable `xsuite` packages listed in `conda_list_xsuite.yml` (the YAML pins many x* packages using `-e git+...`).
- Wrong results shape: check `input_data/*.json` and `code/v*/` driver signatures — many drivers expect certain keys (beam energy, wakes path, linemap json).
- Performance/Tuning: the project expects HPC runs; when optimizing, prefer GPU-enabled drivers (search in `code/` for `_gpu` naming) or multi-threaded scripts (`_omp` suffix).

## Short checklist for AI PRs

1. Is the change scoped to a new `vN/` folder or test script? If no, prefer adding a `vN/` copy.
2. Did you update or add an `input_data/*.json` instead of editing canonical input files?
3. Add or update a small driver script (notebook-free) that reproduces the change in `code/vN/` or `code/test_script/`.
4. Run locally using the referenced conda env and confirm outputs land in `results_local/`.

If anything here is unclear or you want the instructions to mention a particular script (e.g. `code/v13/main_tracking.py` exact flags), tell me which file to inspect and I will add that example.
