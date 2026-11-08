# XSuite HEB: single-bunch instability studies for FCC-ee HEB using xsuite

**Open the experiment interface:** `xsh app` (from anywhere on the laptop; `tools/xsh app` from the clone, `--port N` for a fixed port). Refresh the data first: `make index SITE=cc; make summarise SITE=cc; make pull SITE=cc`.

## Overview
This repository contains xsuite-based tracking and analysis tools for studying single-bunch instabilities in the FCC-ee High Energy Booster (HEB). It complements the PyHEADTAIL studies in the parallel `pyhdt_heb` repository.

## Sites

One file per compute site in `sites/<site>.env`: ssh alias, scheduler (`slurm` or `condor`), clone path, container runtime and image directory, run-state root (`XSH_RUN_STATE`), results root (`XSH_RESULTS`), scheduler options. Sites: `cc` (CC-IN2P3), `jeanzay` (IDRIS), `criann`, `lxplus` (HTCondor). Personal overrides (for example `XSH_MAIL=...`, another `SSH` alias) go in `sites/<site>.local.env`, not tracked. A new site is one more file.

## Branch structure

Each version lives on its own git branch. The active branch contains only the code for that version, with no `code/vXX/` subfolder. The branch name carries the version.

| Branch | Focus                                              | Turns       | Ramp | Inputs        |
|--------|----------------------------------------------------|-------------|------|---------------|
| v17    | MPI parallelization, chunked tracking              | ~2,200      | No   | v24.1         |
| v18    | Experiment manager, checkpointing, energy ramp     | ~12,000     | Yes  | v24.1         |
| v19    | Longitudinal jitter, filamentation analysis        | 60,000      | No   | v24.1         |
| v20    | TMCI intensity scans, transverse moments           | 60,000      | No   | v24.1         |
| v21    | Ramp + TMCI + IBS/wake/SR/SC interplay             | TBD         | Yes  | v26.1         |
| **v22**| **RF 800→650/600 MHz, impedance completeness, limits** | **TBD** | **Yes**| **v26.1 + per-component wakes**|

**Active branch: `v22`**. Plan and findings in `code/V22_PLAN.md`

## Repository structure

```
xsuite_heb/                    (branch: v20)
├── code/
│   ├── _classes/              # utilities61.py, experiment_manager.py
│   ├── _inputs/               # Booster params JSON, lattice JSON, wake CSV
│   ├── _analysis/             # metrics.py, runio.py, summarise.py (analysis modules), views.py, studies/, notebooks
│   ├── _experiments/          # exp_id_{SLURM_JOB_ID} tracking files (per run)
│   ├── run_simulation.py      # Simulation entry point
│   ├── submit_single.sh       # Production SLURM submit
│   ├── submit_test.sh         # 20-min test job
│   ├── test_v20.py            # Test suite (12 static + 10 runtime)
│   └── README.md              # Version-specific notes
├── input_data/                # Shared raw input data (lattice, impedance)
├── conda_list_xsuite.yml
└── XS.yml
```

Previous versions are preserved on their own branches (`v17`, `v18`, `v19`) and are not present on the active branch.

## Key physics (v21)

Three scenarios, updated inputs (lattice v26.1, full wake `heb_wake_total.csv`):

- **ramp**: energy increase 20 → 45.6 GeV, RF + SR + IBS, full lattice
- **tmci**: TMCI threshold vs Np, transverse cross-moments, one-turn map
- **interplay**: IBS + wake + SR + **space charge** (frozen BiGaussian, new), full lattice

Input provenance tracked via `_inputs/upstream.yaml` manifest + `fetch_inputs.py`.

## Getting started

From the laptop clone, on a pushed branch (`SITE` is one of `sites/*.env`):

```bash
make deploy SITE=cc     # clone or fast-forward the site copy of the current branch
make setup  SITE=cc     # install the image of this commit's lock (new site, or after a lock change)
make envcheck SITE=cc   # image present, lock hash and package versions as in the lock
make submit SITE=cc OPTS=--test JOB=code/submit_tmci.sh ARGS="INTENSITY=1e11 TURNS=200"
make status SITE=cc
make logs   SITE=cc ID=<jobid>
make index  SITE=cc     # rebuild the site run index
```

`submit` refuses uncommitted or unpushed laptop code and a site copy at another commit. On the site itself, `tools/xsh-submit [--test] [--time T] [--mem M] [--ntasks N] [--cpus C] code/<job>.sh KEY=VALUE ...` does the same submission. Job resources are in the `# XSH` header line of each job script; `--test` selects the short queue of the site. Every job script starts with `source _job_env.sh`, which loads the site file and runs `python` and `mpirun` inside the image.

Production intensity scan:
```bash
for NP in 1e10 2e10 5e10 1e11 2e11; do
    make submit SITE=cc JOB=code/submit_tmci.sh ARGS="INTENSITY=$NP WAKE=1 IBS=1"
done
```

### Key CLI options (run_simulation.py)
| Flag | Default | Description |
|------|---------|-------------|
| `--intensity` | None (table) | Np override |
| `--wake` | 1 | Enable wakefields |
| `--ibs` | 1 | Enable IBS |
| `--damper` | 0 | Enable transverse damper |
| `--moments` | 1 | Compute cross-moments |
| `--max_mom_order` | 10 | Highest moment order |

## Environment

The simulation runs in a container image built from the lock files in `environment/`:
- `fccee_sim.conda.txt`: conda-forge packages (Python, OpenMPI) by explicit URL and md5;
- `fccee_sim.pip.txt`: the packages the code imports and their dependencies, by exact version;
- `Dockerfile`: base image pinned by digest, plus gcc (xobjects compiles kernels at run time) and git.

`tools/env-hash` gives the 12-character hash of the recipe (Dockerfile and the two lock files). GitLab CI (`.gitlab-ci.yml`) builds the image when `environment/` changes and pushes it as `gitlab-registry.cern.ch/<project>/fccee_sim:<hash>`; `make setup` installs it on a site as `fccee_sim-<hash>.sif`. A job refuses to start when the image's hash differs from the recipe of its commit. Kernels are compiled at run time (about 2 min per job on CC with the image's gcc 13). Each run records the hash, the image and the versions of xtrack, xpart, xfields, xobjects, xdeps, xwakes, numpy, scipy, mpi4py and h5py (`env_*` keys in `metadata.json` and HDF5 `metadata/`).

Changing a version (for example a new xtrack): edit `fccee_sim.pip.txt`, push, wait for the CI image, `make setup SITE=<site>`, then rerun the pilot (`code/submit_rf_campaign.sh pilot`) and compare with the previous image. Branches with the same lock share an image.

## Experiment tracking

Each run creates:
- Lightweight metadata + checkpoint: `$XSH_RUN_STATE/<exp_id>/` (CC: `/pbs/throng/m4cast/projects/fcc-ee/experiments/`)
- HDF5 statistics: `$XSH_RESULTS/<exp_id>/data/output_combined.h5` (CC: `/sps/m4cast/FCCee/_results/_results_ccin2p3/`)
- Tracking file: `code/_experiments/exp_id_<job id>` (runtime only, not tracked by git)

Experiment ID format: `w{wake}_i{ibs}_d{damper}_n{Np_e10}_{origin}_{mode}_{timestamp}`

Auto-resubmit on timeout (`AUTO_RESUBMIT=1`, the default): `_resubmit_lib.sh`. On Slurm the resume job is queued 300 s before the wall and held until the current job ends; on HTCondor it is queued when the job exits.

Run index: `/sps/m4cast/FCCee/_results/run_index.parquet`, one row per run (managed runs and legacy folders: status, code version, inputs, configuration, path, size). Each site has its own index at `<results root>/../run_index.parquet`. Rebuild from the laptop:

```bash
make index SITE=cc
```

```python
import pandas as pd
runs = pd.read_parquet("/sps/m4cast/FCCee/_results/run_index.parquet")
runs.query("scenario == 'tmci' and status == 'completed'")[["exp_id", "code_version", "np_override", "path"]]
```

Inputs per run: `input_<role>_{path,sha256,upstream,version}` for params, lattice, wake, ramp, and `input_method`. Runs record their inputs from d4bbe16 (2026-10-23); older runs get the files of their era (`code/input_eras.yaml`, `input_method = reconstructed:era <commit>`). The app selects runs by version (sidebar, Inputs).

Resources per run (index columns, summed over all jobs of the run, resubmits included): `wall_h`, `cpus`, `cpu_h_alloc`, `cpu_h_used`, `cpu_usage`, `mem_gb_alloc`, `max_rss_gb`, `gpu_h`, `host_cpu_model`, `energy_kwh`, `energy_method`, `co2e_grid_kg`, `co2e_lca_kg`, `footprint_unverified`. `make index` first appends the site's scheduler records (sacct, condor_history) to `<run state>/.accounting/<sched>.tsv`; jobs record their node (CPU model, threads per core, memory) in `job_history`. Energy is measured where Slurm records it (Jean-Zay, RAPL) and estimated otherwise; method, parameters and sources in `sites/footprint.yaml`. A missing input leaves the energy empty and `energy_method` names it. Totals: `xsh scan` (last line), the app (Runs tab, figure provenance).

Summaries: one compact HDF5 file per managed run (series, centroid and head-tail spectra, per-run metrics) and `runs.parquet` (index rows + metrics), in `<results root>/../summaries/`. Built in the image from the index; only new or changed runs are summarised (format in `code/_analysis/summarise.py`). The laptop pulls summaries and views to `results_views/<site>/`. Series are sampled at every turn up to turn 1000, then at most 2000 points. For ramp runs, εn is recomputed as geometric ε × βγ of each turn from the run's cycle file (the simulation stored ε × γ of injection before v22.23); the stored values are kept as `emit_nx_stored`, `emit_ny_stored`.

Turns (app tab): one series against turn, with the time of the turns on a top axis for ramp runs; with a parameter to vary, lines coloured by it, a heatmap (rows = values) or a stack of panels; the cycle of ramp runs (energy and RF voltage, φs or field, `code/_analysis/cycle.py`) in a bottom panel, with the plateau, ramp, overshoot and flat top shaded.

V26.1 cycle files: `code/_inputs/make_cycle_v261.py` writes `cycle_Z_v261.pickle` (upstream FCC Week 2026 design, no overshoot, `_inputs/cycles_upstream/`, provenance.json) and `cycle_Z_overshoot_no_wigglers_v261c.pickle` (overshoot design), both sampled on the V26.1 turn period (`--plot DIR` for figures). Select one with `RAMP_FILE=_inputs/<file>`; the default is still the PA31 cycle (KNOWN_ISSUES.md, issue 3).

```bash
make index SITE=cc
make summarise SITE=cc      # ARGS=--force to summarise every run again
make pull SITE=cc
```

Views: an HTML page per study, built from the summaries, on the site or on the laptop (uv project at the repo root, versions pinned to the image). A study (`code/_analysis/studies/<name>.yaml`, format in its README) sets the selection, scan axis, grouping and thresholds.

```bash
make view SITE=cc ARGS='--study v22_tmci_scan'         # on the site, then make pull SITE=cc
tools/xsh view --study v22_tmci_scan                   # on the laptop: results_views/cc/views/v22_tmci_scan/index.html
```

The page has interactive plots (zoom, pan, hover with the run id; plotly.js from cdnjs, so it needs network), the TMCI waterfall per group and plane, the thresholds per group, and the run table. Each figure links to a vector PDF for papers. Same folder: `runs.parquet`, `thresholds.parquet`, `view.json`.

Laptop setup, once: `uv` installed (`brew install uv`); the ssh aliases of `sites/*.env` (`SSH=`) in `~/.ssh/config` with keys loaded; for lxplus, an open master socket (`ssh -fN lxplus`, Kerberos and OTP). Commands run from the clone root (`tools/xsh ...`) or by absolute path; the first call builds `.venv` from `pyproject.toml` (needs network). Order of a refresh: `make index SITE=x`, `make summarise SITE=x`, `make pull SITE=x`, then `tools/xsh`.

Terminal (laptop, pulled summaries of every site; `tools/xsh <command> --help`):

```bash
tools/xsh runs --where "scenario=='tmci' and status=='completed'"   # one row per run, newest first
tools/xsh scan --study v22_tmci_scan                                 # metrics against N per group, thresholds
tools/xsh compare <run> <run>                                        # parameters that differ, provenance, metrics
tools/xsh sites                                                      # live queue, site code version, image; runs of the last 24 h
tools/xsh app                                                        # workbench in the browser (Panel): explorer, 2D scans, runs, sites, export
```

The app (`code/_analysis/app.py`) reads every pulled site. Explorer: selection by study, site, scenario, status, effects, Q′ or a free query; any parameter as x axis and grouping; provenance of the selection; thresholds; metric and series plots. 2D scans: TMCI waterfalls and a metric map over two parameters. Runs: table, detail and overlay of up to four runs. Export: the HTML view, and paper figures (vector PDF) with a provenance block, in `results_views/figures/<name>/`.

Each run has a seed (`SEED=` in `submit_tmci.sh`, else drawn and recorded): config.json, HDF5 `inputs/seed`, run index column `seed` (NaN for runs before v22.17). Several runs at the same group and scan value are replicas: one curve and threshold each, and the thresholds over replicas as mean and std.

```bash
REPEAT=3 bash code/submit_rf_campaign.sh tmci     # on the site: 3 seeds per point
```

Metrics come from `code/_analysis/metrics.py` (definitions in its docstring): per-run metrics on the HDF5 data read by `runio.py`, stored in the summaries; scan metrics on the summaries. Views and notebooks use the same functions. Check summaries and metrics against the analysis code of a tag on the stored v22 runs (bit-identical expected):

```bash
tools/site.sh cc check-analysis v22.10
```

## HDF5 output structure

| Group | Key | Shape |
|-------|-----|-------|
| `bunch/` | `emit_nx`, `emit_ny`, `emit_s`, `sigma_x/y/z/e`, `mean_x/y/z/px/py` | `(n_turns,)` |
| `moments/` | `mom_x`, `mom_y` | `(n_turns, 11)` |
| `moments/` | `Q_s`, `Q_x`, `Q_y` (Q_x, Q_y: nominal input tunes) | scalar |
| `inputs/` | simulation config | |
| `metadata/` | author, date, project, `code_branch`, `code_version` (git describe), `code_commit`, `input_<role>_{path,sha256,upstream}` for each input file read (roles: params, params_xlsx, lattice, wake, ramp) | |

## MPI

Always use `mpirun -n 4` (never `srun` on login nodes: it requires a SLURM allocation):
```bash
mpirun -n 4 python run_simulation.py --intensity 5e10 --wake 1
```

## Related projects
- PyHEADTAIL implementation: `pyhdt_heb`
- See `code/README.md` for version-specific plan, todo, and changelog
