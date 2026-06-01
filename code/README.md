# V20 — TMCI Intensity Scans

## Physics Focus

Transverse Mode Coupling Instability (TMCI) threshold scans for the FCC-ee High Energy Booster (HEB) at injection energy (20 GeV, Z mode).

TMCI appears when, above a critical bunch intensity, transverse betatron modes couple through the wake field and an unstable mode pair develops. This version measures the TMCI threshold by scanning bunch intensity Np.

## Key Changes from V19

| Feature | V19 | V20 |
|---------|-----|-----|
| Physics focus | Longitudinal jitter / filamentation | TMCI threshold vs. intensity |
| Scan variable | `jitter_amplitude` [0..3 × σ_z] | `Np` (bunch intensity) |
| Jitter | ✓ (coherent ζ offset) | ✗ (removed) |
| Transverse moments | Defined but not called | **Computed and saved every turn** |
| HDF5 new group | — | `moments/` (mom_x, mom_y, Q_s, Q_x, Q_y) |
| Simulation class | `utilities60.py` | `utilities61.py` |
| Experiment ID | `w{w}_i{i}_d{d}_j{j}_{origin}_{mode}` | `w{w}_i{i}_d{d}_n{Np/1e10}_{origin}_{mode}` |

## Transverse Cross-Moments

Per-turn cross-moments saved to HDF5 `moments/` group:

```
mom_x[t, 0]  = <x>(t)                       (centroid)
mom_x[t, ii] = <x · (ζ - <ζ>)^ii>(t)       (order ii = 1..10)
mom_y[t, ii] = same for y
```

Shape: `(n_turns, max_order+1)` = `(60000, 11)` for default settings.

These are the same quantities as PyHEADTAIL's `x_moments_*.h5` (but transposed).

## Folder Structure

```
code/v20/
├── _classes/
│   ├── utilities61.py          main simulation class (moments activated)
│   └── experiment_manager.py   checkpointing / experiment lifecycle (v20 ID format)
├── _inputs/                    same machine parameter files as v19
│   ├── Booster_parameter_table.json
│   ├── heb_ring_z_v24.1_fodo.json
│   └── heb_wake_round_cu_30.0mm.csv
├── analysis/
│   └── analysis_tmci.ipynb     TMCI FFT waterfall analysis
├── run_simulation.py           CLI entry point
├── submit_single.sh            SLURM production job (24h, 4 ranks × 8 OMP)
├── submit_test.sh              SLURM 20-min test job
├── test_v20.py                 test suite (static + runtime)
└── README.md                   this file
```

## HDF5 Output Structure

```
output_combined.h5
├── inputs/        (all simulation parameters, including Np, Qx, Qy, Qs, wake, ...)
├── bunch/         (turn-by-turn: emit_nx, emit_ny, sigma_x/y/z, mean_x/y/z, ...)
├── tunes/         (qx, qy: per-particle tune samples)
├── moments/       (NEW in v20)
│   ├── mom_x      (n_turns, 11) — transverse x cross-moments
│   ├── mom_y      (n_turns, 11) — transverse y cross-moments
│   ├── Q_s        scalar — synchrotron tune
│   ├── Q_x        scalar — horizontal betatron tune
│   └── Q_y        scalar — vertical betatron tune
└── metadata/
```

## Intensity Scan

Typical scan: Np = 1e10 to 2e11 in steps of ~2× (10–15 points). Example:

```bash
for NP in 1e10 2e10 5e10 1e11 2e11; do
    sbatch --export=ALL,INTENSITY=$NP,WAKE=1,IBS=1 submit_single.sh
done
```

Each job produces one `output_combined.h5`. The analysis notebook discovers all files in `RESULTS_DIR` automatically.

## TMCI Analysis

Open `analysis/analysis_tmci.ipynb`. Set `RESULTS_DIR` to the results base folder, then run all cells.

The notebook:
1. Discovers all `output_combined.h5` files and filters by `inputs/wake == True`
2. Loads `moments/mom_x` and `moments/mom_y` (transposes to `(max_order+1, n_turns)`)
3. Computes FFT-based TMCI spectrum per intensity (summed over moment orders)
4. Produces:
   - Per-intensity FFT spectra (semilogy)
   - Waterfall plot: log₁₀(FFT amplitude) vs. Np and ΔQ/Q_s (x and y planes)
   - Single-experiment centroid time evolution

## Running Tests

```bash
# Static checks (no MPI/xsuite needed)
python test_v20.py --stage static

# Full test via SLURM (20 min)
sbatch submit_test.sh
```

## Resuming Interrupted Jobs

Jobs auto-resubmit via `submit_single.sh`. Manual resume:

```bash
sbatch --export=ALL,RESUME=w1_i1_d0_n5_map_z_20260601_120000 submit_single.sh
```

## Targets / Todo

- [ ] Run intensity scan: Np = [1e10, 2e10, 5e10, 1e11, 2e11, 5e11] × particles, wake=1, ibs=1
- [ ] Identify TMCI threshold from waterfall plot
- [ ] Compare x and y plane thresholds
- [ ] Compare with PyHEADTAIL v23 results
- [ ] Scan vs. pipe radius (r_pipe)
- [ ] Scan vs. chromaticity
