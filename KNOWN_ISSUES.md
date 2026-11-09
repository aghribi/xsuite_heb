# Known issues

Errors found 2026-10-26 in the code and inputs of branches v17 to v22. The same file is on each of these branches.
Ramp (cycle) simulations made with the affected code are to be run again (journal STATUS.md, Next).
From v22.27 the summaries tag each run with the entries found in its own data (column `known_issues` of
`summaries/runs.parquet`, numbered as below); the app and `xsh scan` show a warning for tagged runs.

| Issue | Branches | Fixed in |
| --- | --- | --- |
| 1. MPI statistics divided by the number of ranks | v17, v18, v19, v20, v21 before f3a37f62 | f3a37f62 (v21, 2026-06-12) |
| 2. Normalised emittance with the injection gamma during a ramp | v17 to v21, v22 before cb9bf60 | cb9bf60 (v22.23) |
| 3. V26.1 ramp runs use the PA31 cycle file | v21, v22 | not fixed |
| 4. inputs/C = 0 in some HDF5 outputs | v21 (three runs, 2026-06-12 and 2026-07-03) | cause not found |
| 5. IBS rates at the injection energy during a ramp | ramp runs with IBS, origin lattice, before 7a9679d2 | 7a9679d2 (v22.32) |
| 6. IBS rates computed with N / (MPI ranks) | runs with IBS, origin lattice, on more than one rank, before 7a9679d2 | 7a9679d2 (v22.32) |
| 7. IBS has no effect with origin map | runs with IBS = 1, origin map, from v17 `utilities57` on (v16 not determined), before f920136b | f920136b (v22.34) |
| 8. SR at the injection energy on map ramps | runs with ramp, origin map, before d904eac0 | d904eac0 (v22.36) |
| 9. Wake with N / (MPI ranks) | runs with wake on more than one rank | not fixed |
| 10. Map quantum noise too strong by sqrt(2) | runs with origin map and quantum noise, from v21 `utilities62` at the latest, before 67643e21 | 67643e21 (v22.37) |

## 1. MPI statistics divided by the number of ranks

`xt.ParticlesMonitor(num_particles=N)` records particle ids in [0, N) only. On ranks other than 0 the tracked ids
lie outside that range, so their monitors hold zeros, and the combined `sigma_*`, `emit_*`, `mean_*` equal the true
value divided by the number of ranks. Ratios (end/start), growth rates and spectra shapes do not depend on the
scale; absolute sizes, emittances and centroid amplitudes do.

Evidence: on CC, 29 of 53 runs created before 2026-06-13 start with `sigma_z[0]` at 1/2, 1/4 or 1/8 of the matched
`inputs/sigmaz` (January 2026 ramp runs, 2026-05-19 intensity scan); 12 start at 1 (one rank). The rank count was
not recorded. The run index and summaries do not correct these values.

## 2. Normalised emittance with the injection gamma during a ramp

`bunch/emit_nx`, `emit_ny` are stored as the geometric emittance times `self.gamma`, the injection value. During a
ramp this is not the normalised emittance: at the flat top it is low by beta gamma(45.6 GeV) / beta gamma(20 GeV) =
2.28. Fixed-energy runs are not affected. From cb9bf60 on, the simulation uses the monitor beta0 gamma0 of each turn.
The summaries (`code/_analysis/summarise.py`, v22.25+) recompute emit_n of older ramp runs from emit_x, emit_y and the
cycle, with xtrack's turn-to-time mapping (agreement 2.6e-5 with the in-job value of job 62492044).

## 3. V26.1 ramp runs use the PA31 cycle file

With no `--ramp_file`, `utilities62.py` loads `_inputs/cycle_Z_overshoot_no_wigglers.pickle`: the PA31-3.0 cycle.
Every V26.1 ramp run on record (17 on CC, 2026-06-12 to 2026-10-26) used it. Two consequences:
- RF voltage and synchronous phase are the PA31 programme. `_inputs/cycle_Z_overshoot_no_wigglers_v261.pickle`
  differs from it in `voltage_ramp_V` (up to 29 %) and `phi_s` (up to 20 %); energy and time are identical.
- Circumference: every cycle file in `_inputs/` has a turn period of 302.405 us, C = 90 658.745 m (PA31-3.0 value).
  The V26.1 parameter table and line use C = 90 644.836 m. xtrack maps turns to time with the line length, so the
  energy programme runs 1.5e-4 per turn behind the file: 1.8 turns, about 50 MeV, by the flat top. The `_v261` file
  has the same PA31 period.

PA31-3.0 runs (v17 to v20) are consistent: table and cycle share C = 90 658.745 m.

V26.1 cycle files on the V26.1 turn period (v22.30, `code/_inputs/make_cycle_v261.py`): `cycle_Z_v261.pickle`
(upstream FCC Week 2026 design, acc-models/fcc/fcc-ee-heb Energy_ramps d1a3309, no overshoot) and
`cycle_Z_overshoot_no_wigglers_v261c.pickle` (overshoot design). xtrack's turn for entry n is n within 4e-10 turns
(1.85 turns for `cycle_Z_overshoot_no_wigglers_v261.pickle`). The upstream file itself has three time steps
(circumferences 90 649.99, 90 658.745, 90 677.99 m); the conversion resamples it. Not yet the default.

## 5. IBS rates at the injection energy during a ramp

xfields computes one Twiss table when the IBS kick is configured and reads gamma0, beta0 and T_rev0 from it at each
turn. On a ramp they stay at 20 GeV. `code/_classes/ibs_kicks.py` updates them from the particles;
`tests/test_ibs_kicks.py` compares with a Twiss computed at the target energy.

## 6. IBS rates computed with N / (MPI ranks)

xfields sums the weights of the local particles. The bunch is split over the MPI ranks with the weights unchanged, so
each rank computes the rates with N / (ranks): the kick coefficients scale with sqrt(1 / ranks), 0.50 on 4 ranks
(`tests/test_ibs_kicks.py`). The rank count of older runs was not recorded.

## 7. IBS has no effect with origin map

`_set_ibs` configures one kick on the lattice line and appends a second, unconfigured kick to the map line. An
unconfigured kick has `_scale_strength = 0` and returns at once. v10, v11, v14 and v15 place the configured kick in the
map (`components=['ring_map', 'ibskick']`); in v10 and v15 it is a kinetic kick whatever the formalism setting.

Evidence (v22.32, xsuite pins of the project, local, 5000 macroparticles, 200 turns, N = 2.5e10, seed 11, quantum noise
off, `run_simulation.py --origin map`): IBS = 1 and IBS = 0 are bit-identical in all 14 `bunch/` datasets.

From f920136b the kick configured on the lattice is the element placed in the map.

## 8. SR at the injection energy on map ramps

`_set_ramp` made only the RF voltage and lag follow the cycle. Energy loss, damping and quantum noise of the map
kept their 20 GeV values: at the flat top damping was about 12 times too slow. From d904eac0 they follow the cycle, with the
scalings checked against Twiss with radiation of the V26.1 lattice (20, 30, 45.6 GeV, within 1e-3): energy loss E^4,
damping per turn E^3, noise amplitudes E^2.5.

## 9. Wake with N / (MPI ranks)

Each rank builds the wake from its own particles (weight N / total macroparticles), so the wake charge is N / ranks.
`wf_xw.communicator = comm` has no effect: in xfields 0.25.8 and xwakes 0.2.6 only the multi-bunch pipeline reads a
communicator. Evidence (v22.35, CC, jobs 63092520 and 63092521, map, wake on, N = 1e11, 200000 macroparticles, 2000 turns,
seed 1): mean_z over the last 500 turns is -7.22 mm on 1 rank and -2.18 mm on 4 ranks, and sigma_z 4.86 mm and 3.55 mm.
The damper's `communicator=` argument is ignored in the same way. Summaries do not tag this: the rank count of older runs was not recorded.

## 10. Map quantum noise too strong by sqrt(2)

The noise amplitudes were `2 sqrt(eps r / beta)` with `r` the emittance damping rate. The noise acts on one coordinate
per plane and damping on one coordinate at rate `r`, so equilibrium needs `sqrt(2 eps r / beta)`, as in the xtrack test
`test_elements.py` for the longitudinal plane. The map equilibrium emittance and energy-spread variance were twice the
Twiss values. Evidence (v22.36, CC, job 63093180, SR only, map, full Z cycle): at the flat top emit_x = 2.40e-10 m against
1.19e-10 m from Twiss, sigma_delta = 5.33e-4 against 3.76e-4.

## 4. inputs/C = 0 in some HDF5 outputs

Runs `ramp_w1_i1_d1_sc0_c1_j01_r1_nD_map_z_20260612_162036`, `ramp_w1_i1_d1_sc0_c1_j11_r1_nD_map_z_20260612_172110`
and `inte_w1_i1_d0_sc0_c1_j00_nD_map_z_20260703_140857` wrote `inputs/C = 0`; a run of 2026-06-12 wrote 90 644.8.
The summaries take the circumference from the run's parameter table instead.
