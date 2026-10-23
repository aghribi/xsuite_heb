# XSuite HEB — Single-bunch instability studies for FCC-ee HEB using xsuite

## Overview
This repository contains xsuite-based tracking and analysis tools for studying single-bunch instabilities in the FCC-ee High Energy Booster (HEB). It complements the PyHEADTAIL studies in the parallel `pyhdt_heb` repository.

## Paths
Path of code at ccin2p3 cluster `/pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb`
Path of data at ccin2p3 cluster `/sps/m4cast/FCCee/_results/_results_ccin2p3`

## Branch structure

Each version lives on its own git branch. The active branch contains only the code for that version — no `code/vXX/` subfolder. The branch name carries the version.

| Branch | Focus                                              | Turns       | Ramp | Inputs        |
|--------|----------------------------------------------------|-------------|------|---------------|
| v17    | MPI parallelization, chunked tracking              | ~2,200      | No   | v24.1         |
| v18    | Experiment manager, checkpointing, energy ramp     | ~12,000     | Yes  | v24.1         |
| v19    | Longitudinal jitter, filamentation analysis        | 60,000      | No   | v24.1         |
| v20    | TMCI intensity scans, transverse moments           | 60,000      | No   | v24.1         |
| v21    | Ramp + TMCI + IBS/wake/SR/SC interplay             | TBD         | Yes  | v26.1         |
| **v22**| **RF 800→650/600 MHz, impedance completeness, limits** | **TBD** | **Yes**| **v26.1 + per-component wakes**|

**Active branch: `v22`** — plan and findings in `code/V22_PLAN.md`

## Repository structure

```
xsuite_heb/                    (branch: v20)
├── code/
│   ├── _classes/              # utilities61.py, experiment_manager.py
│   ├── _inputs/               # Booster params JSON, lattice JSON, wake CSV
│   ├── _analysis/             # analysis_tmci.ipynb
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

## Key physics — v21

Three scenarios, updated inputs (lattice v26.1, full wake `heb_wake_total.csv`):

- **ramp** — energy increase 20 → 45.6 GeV, RF + SR + IBS, full lattice
- **tmci** — TMCI threshold vs Np, transverse cross-moments, one-turn map
- **interplay** — IBS + wake + SR + **space charge** (frozen BiGaussian, new), full lattice

Input provenance tracked via `_inputs/upstream.yaml` manifest + `fetch_inputs.py`.

## Getting started

### Prerequisites
```bash
conda env create -f conda_list_xsuite.yml
conda activate xsuite_env
```

### Running a test job
```bash
cd code
sbatch submit_test.sh
```

### Production intensity scan
```bash
cd code
for NP in 1e10 2e10 5e10 1e11 2e11; do
    sbatch --export=ALL,INTENSITY=$NP,WAKE=1,IBS=1 submit_single.sh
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

## Experiment tracking

Each run creates:
- Lightweight metadata + checkpoint: `/pbs/throng/m4cast/projects/fcc-ee/experiments/<exp_id>/`
- HDF5 statistics: `/sps/m4cast/FCCee/_results/_results_ccin2p3/<exp_id>/data/output_combined.h5`
- Tracking file: `code/_experiments/exp_id_{SLURM_JOB_ID}` (runtime only, not tracked by git)

Experiment ID format: `w{wake}_i{ibs}_d{damper}_n{Np_e10}_{origin}_{mode}_{timestamp}`

Auto-resubmit on timeout: set `AUTO_RESUBMIT=1` in the submit script.

Run index: `/sps/m4cast/FCCee/_results/run_index.parquet`, one row per run (managed runs and legacy folders: status, code version, inputs, configuration, path, size). Rebuild on CC from `code/`:

```bash
source /pbs/software/redhat-9-x86_64/anaconda/3.11/etc/profile.d/conda.sh && conda activate base
python build_run_index.py
```

```python
import pandas as pd
runs = pd.read_parquet("/sps/m4cast/FCCee/_results/run_index.parquet")
runs.query("scenario == 'tmci' and status == 'completed'")[["exp_id", "code_version", "np_override", "path"]]
```

## HDF5 output structure

| Group | Key | Shape |
|-------|-----|-------|
| `bunch/` | `emit_nx`, `emit_ny`, `emit_s`, `sigma_x/y/z/e`, `mean_x/y/z/px/py` | `(n_turns,)` |
| `moments/` | `mom_x`, `mom_y` | `(n_turns, 11)` |
| `moments/` | `Q_s`, `Q_x`, `Q_y` | `(n_turns,)` |
| `inputs/` | simulation config | — |
| `metadata/` | author, date, project, `code_branch`, `code_version` (git describe), `code_commit`, `input_<role>_{path,sha256,upstream}` for each input file read (roles: params, params_xlsx, lattice, wake, ramp) | — |

## MPI

Always use `mpirun -n 4` (never `srun` on login nodes — it requires a SLURM allocation):
```bash
mpirun -n 4 python run_simulation.py --intensity 5e10 --wake 1
```

## Related projects
- PyHEADTAIL implementation: `pyhdt_heb`
- See `code/README.md` for version-specific plan, todo, and changelog
