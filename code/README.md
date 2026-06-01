# FCCee Collective Effects Simulation - v19

## Overview

**Date of creation:** April 2026
**Author:** Adnan Ghribi
**Branch:** v19 (created from v18)

Version 19 shifts focus from the energy ramping strategy studied in v18 to **longitudinal jitter effects and filamentation** at fixed injection energy.

---

## Motivation

In v18, we studied the full booster cycle including the energy ramp from 20 GeV to 45.6 GeV.
V19 zooms in on what happens at injection energy (Z mode, 20 GeV) over a long tracking window of **60,000 turns**.

The key physical question is:
> How does a longitudinal injection offset (jitter) of ~1 sigma drive filamentation of the bunch distribution in longitudinal phase space, and what are the consequences for beam quality?

---

## Physics Targets

1. **Baseline at 20 GeV, Z mode, 60,000 turns** — establish emittance evolution with all collective effects but no jitter.
2. **Longitudinal jitter scan** — inject the bunch with a longitudinal offset of `jitter_amplitude * sigma_z` (default: 1 sigma). Scan amplitude from 0 to ~3 sigma.
3. **Filamentation characterisation** — quantify how the phase-space distribution spirals and filaments in (zeta, delta) space, and the associated emittance growth.
4. **Collective effects interplay** — compare filamentation with and without IBS, wakefields, and synchrotron radiation damping.

---

## Key Differences from v18

| Feature              | v18                                      | v19                                         |
|----------------------|------------------------------------------|---------------------------------------------|
| Tracking window      | ~12,000 turns (full cycle with ramp)     | **60,000 turns** (injection energy only)    |
| Energy ramp          | Yes (20 -> 45.6 GeV)                     | **No** (fixed 20 GeV)                       |
| Jitter type          | Transverse only (x/y offset, on/off)     | **Longitudinal** (zeta offset, configurable amplitude) |
| Primary observable   | Emittance evolution through ramp         | **Longitudinal filamentation + emittance**  |
| New utilities file   | utilities59.py                           | **utilities60.py**                          |

---

## Implementation Plan

### Step 1 - Baseline tracking (no jitter)

Run 60,000-turn simulations at 20 GeV (Z mode, map and lattice origin) with all combinations of:
- wake: 0/1
- ibs: 0/1
- damper: 0/1
- jitter: 0

This establishes the steady-state beam evolution and the natural emittance growth rates at injection energy, to be used as the reference for interpreting jitter effects.

### Step 2 - Longitudinal jitter implementation (`utilities60.py`)

Extend `utilities59.py` with:
- **Remove energy ramp logic**: `ramp` flag is deprecated; simulations always run at fixed injection energy.
- **`jitter_amplitude` parameter** (float, default `1.0`): amplitude of the longitudinal offset at injection, in units of sigma_z. Stored in HDF5 `inputs` group for traceability.
- **Longitudinal jitter application**: after matched-gaussian bunch generation, all particles are shifted coherently:
  ```python
  if self.jitter:
      self.particles.zeta += self.jitter_amplitude * np.std(self.particles.zeta)
  ```
  This models an injection timing jitter that displaces the bunch centroid in longitudinal phase space by `jitter_amplitude * sigma_z` at turn 0. The subsequent synchrotron motion causes the distribution to rotate and filament.

### Step 3 - Jitter amplitude scan

Submit a parameter scan over `jitter_amplitude`:
- Values: 0.0, 0.5, 1.0, 1.5, 2.0, 3.0
- For each: map and lattice origin, with and without collective effects.
- 60,000 turns each.

### Step 4 - Filamentation analysis (`analysis/`)

Two analysis notebooks:

**`analysis_01.ipynb`** — Standard emittance evolution analysis (adapted from v18):
  - Evolution of `emit_nx`, `emit_ny`, `emit_s`, `sigma_z`, `sigma_e` vs turn
  - Comparison across jitter amplitudes

**`analysis_filamentation.ipynb`** — Phase-space filamentation:
  - Longitudinal phase space snapshots (zeta, delta) at selected turns (e.g., 0, 100, 500, 1000, 5000, 10000, 30000, 60000)
  - Action variable J_z evolution: quantify the growth of the effective longitudinal emittance
  - Filamentation timescale estimate (turns to reach new equilibrium)
  - Comparison with/without IBS and wakefields

---

## Folder Organisation

```
code/v19/
├── README.md                   # This file
├── _classes/
│   └── utilities60.py          # Main simulation class (based on utilities59 + long. jitter)
├── _inputs/
│   ├── Booster_parameter_table.json
│   ├── heb_ring_z_v24.1_fodo.json
│   └── heb_wake_round_cu_30.0mm.csv
├── analysis/
│   ├── analysis_01.ipynb       # Emittance evolution analysis
│   └── analysis_filamentation.ipynb  # Longitudinal phase-space filamentation
├── logs/                       # SLURM job logs
├── run_simulation.py           # Entry point (updated for v19)
├── submit_single.sh            # MPI/CPU job submission script
└── submit_array.sh             # Parameter scan submission script
```

---

## Run Parameters (defaults for v19)

```bash
python run_simulation.py \
    --wake 1 \
    --ibs 1 \
    --damper 0 \
    --jitter 1 \
    --jitter_amplitude 1.0 \
    --origin map \
    --turns 60000 \
    --mode z \
    --kernel omp
```

Note: `--ramp` is removed. All simulations run at fixed injection energy (20 GeV, Z mode).

---

## Todo List

### Infrastructure
- [ ] Create `utilities60.py` from utilities59.py with longitudinal jitter support
- [ ] Add `--jitter_amplitude` argument to `run_simulation.py`
- [ ] Remove `--ramp` argument from `run_simulation.py` (set to False internally)
- [ ] Update `submit_single.sh` defaults: `TURNS=60000`, `RAMP=0`, `JITTER_AMPLITUDE=1.0`
- [ ] Update `submit_array.sh` to scan over `jitter_amplitude` values
- [ ] Symlink or copy `_inputs/` from v18 (same machine parameters)

### Physics / Simulation
- [ ] Run baseline (no jitter) at 60,000 turns: map + lattice, w0/w1 × i0/i1 × d0/d1
- [ ] Run jitter scan: amplitude = 0.0, 0.5, 1.0, 1.5, 2.0, 3.0 (map origin first for speed)
- [ ] Verify longitudinal jitter is correctly stored in HDF5 `inputs/jitter_amplitude`
- [ ] Confirm `sigma_z` and `mean_z` are properly recorded each turn (already done in v18)

### Analysis
- [ ] Adapt `analysis_01.ipynb` from v18 for 60,000-turn / no-ramp context
- [ ] Create `analysis_filamentation.ipynb` with phase-space snapshot capability
- [ ] Implement filamentation metric (longitudinal emittance growth, action distribution width)
- [ ] Document results and produce summary plots

---

## Output Structure

Results are saved to SPS storage following the same convention as v18:

```
/sps/m4cast/FCCee/_results/_results_ccin2p3/
└── w1_i1_d0_j1_map_z_<timestamp>/
    ├── data/
    │   ├── output_combined.h5   # Final statistics (after complete run)
    │   └── output_live.h5       # Live statistics (updated at checkpoints)
    └── figures/
        └── phase_space/
            └── initial_distribution.png
```

The `inputs` group in the HDF5 file will contain:
- All previous inputs (wake, ibs, damper, jitter, mode, origin, ...)
- **`jitter_amplitude`**: float, amplitude of longitudinal offset in units of sigma_z
- **`ramp`**: always `False` in v19

---

## Dependencies

Same as v18:
- Python 3.11+
- xsuite (xtrack, xfields, xobjects, xpart, xwakes, xcoll)
- mpi4py, h5py, numpy, scipy, tqdm, nafflib
- Conda environment: `/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim`

---

## Changelog

### v19 (April 2026)
- Removed energy ramp: all simulations at fixed 20 GeV injection energy
- Added longitudinal jitter (coherent zeta offset at injection), configurable amplitude
- Tracking window extended to 60,000 turns
- New filamentation analysis notebook
- Jitter amplitude stored in HDF5 metadata for traceability

### v18 (January 2026)
- Experiment-centric architecture with unique experiment IDs
- Time-based checkpointing and auto-resume across SLURM job limits
- Job chaining for multi-day simulations
- Energy ramp from 20 GeV to 45.6 GeV (Z mode)
