# Known issues

Errors found 2026-10-26 in the code and inputs of branches v17 to v22. The same file is on each of these branches.
Ramp (cycle) simulations made with the affected code are to be run again (journal STATUS.md, Next).
From v22.27 the summaries tag each run with the entries found in its own data (column `known_issues` of
`summaries/runs.parquet`, numbered as below); the app and `xsh scan` show a warning for tagged runs.

| Issue | Branches | Fixed in |
| --- | --- | --- |
| 1. MPI statistics divided by the number of ranks | v17, v18, v19, v20, v21 before f3a37f62 | f3a37f62 (v21, 2026-06-12) |
| 2. Normalised emittance with the injection gamma during a ramp | v17 to v21, v22 before cb9bf60 | cb9bf60 (v22.23) |
| 3. V26.1 ramp runs use the PA31 cycle file | v21, v22 | V26.1 cycle files v22.30; no default cycle, a ramp run without one is refused (2bec890, v23.9.3), approved 2026-12-21 |
| 4. inputs/C = 0 in some HDF5 outputs | v21 (three runs, 2026-06-12 and 2026-07-03) | cause not found; not reproduced on v23, closed 2026-12-21 |
| 5. IBS rates at the injection energy during a ramp | ramp runs with IBS, origin lattice, before 7a9679d2 | 7a9679d2 (v22.32) |
| 6. IBS rates computed with N / (MPI ranks) | runs with IBS, origin lattice, on more than one rank, before 7a9679d2 | 7a9679d2 (v22.32) |
| 7. IBS has no effect with origin map | runs with IBS = 1, origin map, from v17 `utilities57` on (v16 not determined), before f920136b | f920136b (v22.34) |
| 8. SR at the injection energy on map ramps | runs with ramp, origin map, before d904eac0 | d904eac0 (v22.36) |
| 9. Wake with N / (MPI ranks) | runs with wake or damper on more than one rank | f63bdf96 (v23.4) |
| 10. Map quantum noise too strong by sqrt(2) | runs with origin map and quantum noise, from v21 `utilities62` at the latest, before 67643e21 | 67643e21 (v22.37) |
| 11. Longitudinal wake sign inverted | runs with wake | 7bf0dad6 (v23.5) |
| 12. Wake normalised to <beta>, applied at the local beta | runs with wake | 40c6028 (v23.6) |
| 13. Lattice ramp: RF lag fixed at injection | ramp runs, origin lattice | de30bab (v23.7) |
| 14. Resume drops or repeats turns | resumed runs (more than one job) | af60346d (v23.1) |
| 15. Resume after a hard kill fails; resubmit without progress | timed-out or killed jobs | af60346d (v23.1) |
| 16. IBS kick not at minimum dispersion; map without dpx | runs with IBS | 44a683b4 (v23.3) |
| 17. Vertical coupling of the parameter table ignored | all runs (radiation is always on) | 70a9c0cc (v23.2) |
| 18. One failing MPI rank desynchronises the others | runs on more than one rank | af60346d (v23.1) |
| 19. Analysis metrics and levels | views and results R-0002 to R-0009 | 8b451ed (v23.8) |
| 20. Map model omissions | runs with origin map | dpx 44a683b4 (v23.3), Q'' de40478 (v23.6); others limits, measured (v23.9) |
| 21. Minor items | see entry | per item: af60346d (v23.1), aa85ff4a (v23.4), 513ee30 (v23.6), 3011f940 and ab26ab4e (v23.9); rest open, listed |
| 22. Tunes lowered by the lattice slicing | all runs (map and lattice use the sliced tunes) | 44a683b4 (v23.3) |
| 23. Matched bunch longitudinally mismatched on the lattice | runs with bunch matched, origin lattice | e45a7b6 (v23.7) |
| 24. Lattice tapered at the energy of the optics file | runs whose energy differs from the optics file energy | f7158fb (v23.7) |
| 25. Map longitudinal equilibrium fixed to the RF of the parameter table | map runs whose RF differs from the table, map ramps | 0d8ec05 (v23.7) |
| 26. Map quantum excitation short of the lattice diffusion | runs with origin map and quantum noise | 29da1ab (v23.7) |
| 27. Map RF phase without the lattice taper phase | runs with origin map on a tapered lattice | d051410 (v23.7) |
| 28. Map chromatic phase counted twice about the closed-orbit delta | runs with origin map | 579bbfa (v23.7) |
| 29. Map longitudinal segment block off the lattice at W | runs with origin map, large closed-orbit delta (booster W and above) | e79ce87 (v23.7), fixed energy; ramps not fixed (within 1e-5 at Z) |
| 30. Map dispersion transform not symplectic, RF segment moves x | runs with origin map and dispersion | e79ce87 (v23.7) |
| 31. Map damps positions and not angles | runs with origin map | e79ce87 (v23.7) |
| 32. Map ramp damping with the partition of injection | ramp runs, origin map | a6e5043 (v23.7) |
| 33. Map ramp quadrupole radiation about a stale delta_co | ramp runs, origin map, from 62ae0e1 | 12b482c (v23.7) |
| 34. Map ramp quantum excitation scaled from injection | ramp runs, origin map, quantum noise | 5e5c4cb (v23.7) |
| 35. Map chromatic phase without the Montague boundary terms | runs with origin map and wake, from e45a7b6 | 96aa674 (v23.7) |
| 36. Map optics at the wake kick fixed in delta | runs with origin map and transverse wake | fixed in v23.9.1 (4d423b6), benchmark PASS (R-0025), approved 2026-12-15 |
| 37. Segmented map does not conserve the lattice closed orbit, Qs, damping and equilibria | runs with origin map | e2d8e67, 62ae0e1 (v23.7) |
| 38. IBS kick strength depends on the particle count per MPI rank | runs with IBS on more than one rank | 227eaab (v23.9.2), approved 2026-12-18 |
| 39. Transverse wake 1000 times too strong | runs with wake on v19, v20, and v21 before 6dbc0828 | 6dbc0828 (v21, 2026-06-03) |
| 40. Parameter table: mode labels w and h swapped | runs with MODE=w or MODE=h (V24 to V26.2 tables) | open |
| 41. Wake tables on the 0.030 mm grid filter the short-bunch resistive wall | runs with the 0.2 and 0.1 mm resistive-wall tables (`*_rw0.2`, `*_rw0.1`, wall matrix) | e06c703 (v23.9.7), benchmark T1 (+1.14 % in sigma_delta at 0.1 mm), approved 2026-12-28; existing `*_rw0.2`, `*_rw0.1` tables stay on 0.030 mm |
| 42. Wake window from the turn-0 extremes; particles outside get no kick, uncounted | every run with wake or damper | d80451e (v23.9.4), B42a, B42c pass, B42b late state equal (44 to 88 particles outside during the transient), approved 2026-12-26; window too narrow at 2.5e11 (44): fix A e6da99b (v23.9.5), default +-20 sigma_z with 1000 slices, B42d pass, approved 2026-12-27; fix C c02c8b6 (slice width as the input, WAKE_DZ required until the rule value), B42e pass, approved 2026-12-27 (v23.9.6); default width from the table, m 5.3 from T1: f79e779 (v23.9.8), B42f pass, approved 2026-12-28 |
| 43. Turn-by-turn monitor 240 B per particle-turn; undersized jobs killed after setup | runs above about 1e6 macroparticles per 64 GB node | check before setup on v23; monitor rework deferred (`code/MONITOR_REFACTOR_PLAN.md`) |
| 44. Injection centroid transient at high intensity: the matched bunch starts away from the stable point with wake | runs with wake not started from the equilibrium, 2.5e11 most | 6ac7500, ea7ac37 (v23.9.4), B44c and B44b 1e11 pass, 2.5e11 microwave growth after 25 turns, approved 2026-12-26 |
| 45. Turns before a non-finite stop not written | runs stopped on non-finite coordinates on more than one rank | 3a207f8 (v23.9.9), B45 pass, approved 2026-12-29 |
| 46. Wake applied in one kick per turn: the late state depends on the table smoothing through the one-kick map | runs with wake at smoothing 0.2 mm and below (0.2 mm: sigma_delta twice the distributed value in the solver); 0.4 mm by 13 to 17 % | open; confirmed in tracking (T46, 2026-12-31: ratio 0.87 with the wake over 10 kicks against 2.05 with one); fix to design |
| 47. On the map, the plane without transverse wake damps 3.5 % faster while the other plane is blown up | runs with origin map and a transverse wake, blown up in one plane | explained (quadrupole radiation term of the map, by design); lattice comparison open |
| 48. After a particle loss, later chunks count the lost particles again in the turn-by-turn statistics | runs with particle losses over more than one chunk (any origin) | cef4436 (v23.9.10), B48 pass, approved 2026-12-30; samples and per-particle tunes of lost particles NaN: 56e7a0d (v23.9.11), B48b pass |

Issues 11 to 21 come from the audit of v22.37 (2026-11-09/10); issue 22 was found in v23 step 2 (2026-11-12),
issues 23 to 35 in v23 step 7 (2026-11-27 to 2026-12-09), issue 36 in the Q' = 2 review (2026-12-13),
issue 37 in v23 step 7 (recorded 2026-12-15), issue 38 in study 1 test 1 (2026-12-17), issue 39 in the past-study
inventory (recorded 2026-12-21; fixed 2026-06-03 without an entry). Fixes, benchmarks and order: `code/V23_PLAN.md`.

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
(circumferences 90 649.99, 90 658.745, 90 677.99 m); the conversion resamples it.

v23: there is no default cycle. A ramp run without `--ramp_file` (`RAMP_FILE=` in `submit_ramp.sh`) is refused at
setup; `submit_ramp.sh` takes the turn count from the file. Every v23 cycle study passes its file.

## 5. IBS rates at the injection energy during a ramp

xfields computes one Twiss table when the IBS kick is configured and reads gamma0, beta0 and T_rev0 from it at each
turn. On a ramp they stay at 20 GeV. `code/_classes/ibs_kicks.py` updates them from the particles;
`tests/test_ibs_kicks.py` compares with a Twiss computed at the target energy.

## 6. IBS rates computed with N / (MPI ranks)

xfields sums the weights of the local particles. The bunch is split over the MPI ranks with the weights unchanged, so
each rank computes the rates with N / (ranks): the kick coefficients scale with sqrt(1 / ranks), 0.50 on 4 ranks
(`tests/test_ibs_kicks.py`). Managed runs record the rank count (`metadata.json`, `mpi_size`).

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
The damper's `communicator=` argument is ignored in the same way, so the damper acts on the centroid of each rank.
The ranks are tracked as independent sub-bunches and their statistics pooled as one bunch: centroid differences
between ranks appear as size and emittance. Managed runs record the rank count (`metadata.json`, `mpi_size`); from
v23 the run index carries it and the summaries tag runs with wake or damper on more than one rank, or with the rank
count unknown.

Fixed in f63bdf96: the slice sums of all ranks are summed after every slicing, so the wake sees the whole bunch, and
the damper kicks with the centroid of the whole bunch. `code/test_wake_ranks.py`: kicks on 4 ranks equal the 1-rank
kicks to 1e-15 of the rms kick (2.5 before the fix); on 1 rank the kicks are bit-identical to xwakes. Benchmark
in `code/V23_PLAN.md` step 4: mean_z, sigma_z, centroid spectra and damper time agree on 1 and 4 ranks.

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

Not reproduced on v23: the 129 runs of the study 2 scan (CC 675641 to 690869) hold C = 90 644.836 m. Closed
2026-12-21 (user), cause not found; the summaries keep the check.

## 11. Longitudinal wake sign inverted

`heb_wake_total.csv` gives a longitudinal wake whose loss factor for a 4 mm Gaussian bunch is -515 V/pC. The real
part of the impedance of the same model gives +500 V/pC, and xwakes counts an energy loss as positive (resonator
with Rs > 0: W(t > 0) > 0). The table is read as is (`utilities62.py:2400`), so the bunch gains energy from its own
wake. Evidence (audit, xsuite pins, local, map, N = 1e11): +8.24 MeV gain per pass; mean_z -6.08 mm, +6.05 mm with
the sign flipped; a loss moves zeta to positive values. Every wake file of `_inputs/` has the same sign. Effect on
TMCI thresholds not measured.

Fixed in 7bf0dad6: `code/_classes/wake_table.py` reads every HEB wake table and negates the longitudinal column. With
the xwakes resonator as reference (wake and impedance kick factors agree to 1.004 longitudinal, 1.000 dipolar), the
table gives -1.031 times the loss factor of Re Z, and +1.022 / +0.968 times the dipolar kick factors of Im Z: only
the longitudinal sign differs. All components (resistive wall from IW2D, bellows, BPMs, RF) and all tables of
`_inputs/` and `input_data/` have the same longitudinal sign. One pass of a 4 mm bunch at 1e11 loses 8.28 MeV
(8.01 MeV from Re Z). The IW2D resistive-wall tail is -0.96 times the xwakes classic thick-wall wake (Xsuite
physics manual Eq. 16.6.5), which the manual says IW2D wakes follow. Checked in code/V23_PLAN.md step 5: one-pass
loss against the loss factors, Haissinski stationarity at 0 to 1e11 (the old sign leaves it), production mean_z
+6.47 to +6.49 mm.

## 12. Wake normalised to <beta>, applied at the local beta

The dipolar wakes of the table are normalised to the average beta of the ring model. xwakes applies the kick at the
wake element, where beta is the local value: 39.07 / 59.30 m on the map (the IBS kick point, issue 16) and 77.04 /
71.25 m at the start of the lattice line. With the smooth values C / (2 pi Q) = 39.18 / 50.93 m and ring averages
58.4 / 68.2 m, the map kick is 0.67 / 0.87 of nominal and the lattice kick 1.97 / 1.20 times the map kick. The
normalisation of the upstream model is to be confirmed with its author (K.H. Kim). Checked in code/V23_PLAN.md
step 6: <beta> 58.218 / 68.092 m at source; at Q' = 0 the map and lattice coherent tune shifts per unit kick
agree in both planes at N 1e9 to 1e10 within the seed limit or 2 % (criterion approved after the results;
x at 1e9 differs by 4 %, within its seed limit). At Q' = 2 one map at the kick point stays above the lattice
in y by 0.9 to 2.5 % (step 9).

## 13. Lattice ramp: RF lag fixed at injection

On the lattice, `_set_ramp` makes only the RF voltage follow the cycle; the lag stays at its injection value
(`utilities62.py:1186`, 178.83 deg). The stable zeta moves to +38 mm at the flat top (peak +41 mm, one electron
tracked through the cycle), outside the wake window of about +-39 mm, so the wake partly vanishes near extraction.
No lattice ramp with wake is on record. Also open: the cycle file phi_s at injection (1.82 deg) differs from
arcsin((U0 + dE) / V) (1.17 deg).
Fixed in v23.7 (de30bab): the lattice cavity lag follows the cycle with the lag program of the map. One electron
(B7a): stable zeta at most 75 um over the cycle, control with the old lag +38.2 mm. Booster Z ramp at 2.5e10 with
wake: the bunch stays inside the wake window on every turn, head at most +20.5 mm (V23_PLAN.md step 7, rung 5).

## 14. Resume drops or repeats turns

The main HDF5 file is written at the end of `_track`. On resume, `_write_statistics2` prepends what the file holds
to the new turns without comparing its length with the resume turn (`utilities62.py:2860-2886`), and the live file
that holds the turns in between is overwritten (`:2988`). After a hard kill the turns between the last main-file
write and the checkpoint are lost, and later turns sit at the wrong index. A completed run can be resumed, which
repeats its tail (`run_simulation.py:456, 478`). Evidence: audit test with `_write_statistics2`, resume at turn 4000
of 8000 with 2000 turns stored: 6000 turns written, index 2000 holds turn 4000. On CC, 25 of 401 completed runs
(April to July 2026, 60000 turns) hold a number of turns other than n_turns; 21 had more than one job, one holds
61660 turns.

## 15. Resume after a hard kill fails; resubmit without progress

A job killed with the main file open leaves the SWMR flag set (`libver="latest"`); reopening fails and the call to
`h5clear` (`utilities62.py:1092`) fails too, as `h5clear` is not in the image. `_resubmit_lib.sh:53` resubmits a crashed
job when a checkpoint exists, without checking progress. Evidence: CC jobs 63093539 and 63093540 (v22.37) reached
their wall time, then each resubmitted 40 times (RSB_MAX) in 7 minutes, all failing at init. Also: `WALL_TIME=86400`
is fixed in `submit_tmci.sh`, `submit_interplay.sh`, `submit_sc.sh`, `submit_ramp.sh` whatever `--time`; resubmits pass
no `--time` or `--mem`; the checkpoint is not written atomically (`experiment_manager.py:505`), and a corrupt one
restarts the run from turn 0; code and input hashes are recorded at resume but not compared.

## 16. IBS kick not at minimum dispersion; map without dpx

The kick point is the smallest signed dx among the 10 points whose beta x is closest to C / (2 pi Qx)
(`utilities62.py:1275-1277`). On the production-sliced lattice this is `drift_mb_dis_exp_a.a1.001..3`, s = 720.37 m,
beta 39.07 / 59.30 m, dx = 4.63 mm, dpx = 1.08e-3, Hx = 6.47e-5 m; the ring minimum of Hx is 1.2e-10 m. The map
carries dx but not dpx (Hx 2.2e-6 m there). Computed extra horizontal heating from the dispersion: about 18 % of
the IBS emittance rate on the lattice, 0.6 % on the map. Evidence (CC, v22.35 lattice and v22.37 map, 20 GeV,
20000 macroparticles, 3 seeds, turn 7900): emit_x with IBS over SR only is 1.138 / 1.119 (lattice / map) at
N = 2.5e10 and 1.440 / 1.385 at 1e11; sigma_delta agrees within 0.2 %.

The growth rates already hold the dispersive heating (Hx term, ring average); a delta kick at a point with
dispersion adds it a second time (xsuite/xfields issue 233). Fixed in f57934a, 7fdedf2 and 44a683b4 (v23.3): the kick point is the point with
Hx below 1e-3 of the ring average nearest the smooth beta in both planes (V26.1: beta 64.8 / 31.3 m, Hx 6e-12 m),
the map carries dpx and dpy, and the delta kick moves x, px, y, py by the dispersion so the betatron coordinates
are unchanged (checked in code/V23_PLAN.md step 3). The kinetic formalism is refused: its coefficients depend on
the beam size at the kick point (xsuite/xfields issue 232); no stored run used it.
Upstream: fixed in xfields 0.28.2 (2026-11-19; PRs 235 seeded kicks, 236 betatron-preserving delta kick, 237
kinetic coefficients along the ring; issues now xsuite 1004 to 1006). The pins stay at xfields 0.25.8 with the local
correction until a pin bump is decided.

## 17. Vertical coupling of the parameter table ignored

The parameter table gives `COUPLING` = 0.002 and, for Z, `EQ_EMITTANCE_Y_EXTRACTION` = 2.38e-13 m (0.002 x the
horizontal value). `utilities62.py:362` sets `coupling = 0.01` ("not in table") and never uses it; `:390` sets the
vertical equilibrium with a fixed 2e-3. The map vertical noise takes the equilibrium from the Twiss of the
uncoupled lattice (`:1322`), close to zero, and the lattice has no coupling. Evidence (CC, v22.37, map, Z cycles, SR
only): emit_y at the end of the flat top is 1.5e-16 m (hold4s) and 8.6e-17 m (overshoot), still falling. With IBS
the flat-top emit_x grows from 1.14 to 2.32 times SR only between turns 14000 and 25200 (N = 2.5e10) while emit_y
falls from 9e-13 to 1.5e-16 m.

Fixed in 70a9c0cc (v23.2): the vertical equilibrium is `COUPLING` x eq_gemitt_x of the turn energy, as py noise at the map
point on the map and on the lattice.

## 18. One failing MPI rank desynchronises the others

An exception on one rank leaves the others in a different collective (`utilities62.py:4144-4163`); `valid_data` can
drop a rank from the statistics without a message. Evidence: audit test, 4 ranks, MPICH: barrier errors, exit 1
(OpenMPI 5.0.8 of the image not tested). The gather fallback writes to `code/` without the job id (`:3764`) and
checks the size per rank while the root receives the sum.

## 19. Analysis metrics and levels

- Mode-0 tune shift is taken relative to the lowest-N run of the group (`metrics.py:95-108`); near the -1 Qs
  crossing it reads high.
- Growth rates are fitted over the second half of the turns (`metrics.py:66-75`) and miss instabilities that
  saturate earlier (R-0003).
- The levels 2e-4 /turn, 1.05 and 1.0 of the studies are not derived; 1.0 was set after the results (R-0004).
- Resumed runs: `output_live.h5` is not read (`utilities62.py:2859-2891`).
- `summarise.py` `VERSION` was not bumped for issues 5 to 10, so kept summaries carry old tags; `has_code` reads the
  commit of the last job only.

R-0002 to R-0009 depend on these and on issues 9, 10, 11, 12, 17.

## 20. Map model omissions

Found as listed by the audit, corrected after reading the code (V23_PLAN.md step 9):

- dpx at the kick point: fixed with issue 16 (44a683b4, v23.3).
- Second-order chromaticity (Q''x = 726, Q''y = 25; the audit called it amplitude detuning, "ddQ"): 18 % of the
  linear chromatic shift at 1 sigma_delta, 54 % at 3 sigma. On the map from de40478 (v23.6). Amplitude detuning
  is on the map (`detuning`).
- Quadrupolar wakes: the wake table holds the longitudinal and dipolar components only, so map and lattice both
  omit them. For an axisymmetric chamber they vanish by symmetry; their size for the other elements is not known.
- Space charge: lattice only (the map refuses it), computed once from the injected beam (dQy = -7.6e-3).
- Wake window fixed at the first turn, [-40, +41] mm: 2.9 % of particles outside at N = 2e11 after 1500 turns.
- Kick point: the map kicks at alfx = -2.64, the lattice at ip_1 (alfx about 0); see issue 21, jitter.
- At Q' = 2 the map y tune shift with wake lies above the lattice by 0.9 to 2.5 % (one map at the kick point;
  0.1 to 0.4 % with 16 segments, `--map_cuts`), and its chromatic response has the opposite sign to the
  lattice and to two solvers (DELPHI, Sacherer). Cause not found then. At the Q' = 2 test (R-0020,
  after the step 7 map fixes) the signs agreed; the remaining gap was KNOWN_ISSUES 36 (fixed in v23.9.1, R-0025). At Q' = 0 map and lattice agree within 0.8 %
  (V23_PLAN.md step 6).
- The map applies damping around the local delta that the lumped energy loss leaves: the stable zeta moves by
  -36 um at the 45.6 GeV flat top (-0.163 mm in all from the lumped model, explained to 0.2 %; step 7).

The map also shifts the tune by Q' times the mean delta at its entry. `LineSegmentMap` applies the chromatic phase
before the RF kick and the lumped energy loss, so the bunch enters at a mean delta of -U0 / (2 E): -3.3e-5 measured,
-3.28e-5 from 1.312 MeV at 20.0 GeV. The 6d tune given to the map already holds the lattice closed-orbit delta, so the
shift is not compensated: -6.5e-5 per plane at Q' = 2 (measured x -8.5e-5, y -6.5e-5 against -1.5e-5, +0.6e-5 at
Q' = 0; V23_PLAN.md step 6, E4 follow-up). It cancels in tune shifts taken against a wake-off run of the same origin.

## 21. Minor items

- emit_s is computed about zero, not about the centroid; on ramps the centroid moves. Fixed in 3011f940 (v23.9),
  which also stores beta_s on `bunch/emit_s`.
- PA31 cycle V[0] differs by 9 % from the table voltage at injection. A property of the PA31 file; no default
  cycle in v23 (issue 3), the V26.1 files are used.
- The cycle files hold the total energy; the ramp gave it to xtrack as kinetic energy, so the reference sat
  511 keV (2.6e-5) above the table from turn 0 on ramp runs. The bunch, made at the table energy, starts 2.6e-5
  off momentum: a coherent synchrotron oscillation of the centroid, about 100 um at 20 GeV on the V26.1 map
  (alpha_c C dE/E / (2 pi Qs) = 101 um; tracked 128 um against 40 um with the fix, 3 % and 1 % of sigma_z), damped
  with the longitudinal damping time (15245 turns). Second moments 2e-5 to 5e-5. Affects every ramp run (study 1
  R-0021, R-0028: wake off, emittance ratios not moved at that level). Fixed in 2bec890 (v23.9.3), approved
  2026-12-21: total energy.
- Transverse jitter: offset A std(x) at the generation point gives an action (1 + alpha^2) A^2 eps / 2; on the
  map (alfx -2.63, alfy +1.19) 8.1 times (x) and 2.4 times (y) that of the lattice (measured, V23_PLAN.md B9c; was
  listed as 1.98). Fixed in ab26ab4e (v23.9): offset A in normalised coordinates, the same action on both origins.
- `correct_trajectory` does nothing: call removed in 3011f940 (v23.9). `chromaticity=0` is ignored on the lattice:
  fixed in 513ee30 (v23.6), Q' matched to zero with the arc sextupoles.
- Damper gain 1/310 gives an amplitude damping time of 619 turns; the 310 turns set after the coupled-bunch
  studies are an amplitude damping time (user, 2026-11-19). Fixed in aa85ff4a (v23.4): gain 1 - exp(-2 / 310).
- The 800 MHz reference wake differs by 1 % from `heb_wake_total.csv`. Cause: the component tables end at
  199.9975 mm, the total grid at 200 mm, and `rf_scaling.component` set that last point to zero in every
  `wake_scaled` table. Elsewhere the component sum equals the upstream total to 1e-14. Fixed in 2bec890, approved
  2026-12-21: last
  step extrapolated, tables rewritten (8.9e-7 of the peak from the upstream total); tracking bit-identical
  (800 MHz, 3e10, 1e5 particles, 300 turns): the wake window does not reach 200 mm.
- IBS uses `numpy.random.default_rng()` without the run seed: IBS runs are not reproducible from their seed. Fixed
  in af60346d (v23.1).
- Lost particles stay in the moments (monitor rows of zeros). Without an aperture a particle is lost only beyond
  |x| or |y| = 1 m (xtrack global limit), so only runs that blew up are affected. Fixed in 3011f940 (v23.9): moments
  over the particles alive, `bunch/n_alive` per turn.
- Parameter table, Z: `NORM_EMITTANCE_Y_EXTRACTION` = 3.7e-11 does not follow from `EQ_EMITTANCE_Y_EXTRACTION`;
  in the other modes it equals it, without gamma. Not read by the code (`EQ_EMITTANCE_Y_EXTRACTION` x gamma). An
  upstream table value (acc-models fcc-ee-heb, provenance.json): to report upstream; the local copy stays as fetched.

## 22. Tunes lowered by the lattice slicing

The code slices the thick elements of the lattice (Teapot 2, bends 3, quadrupoles 5, sextupoles 3,
`utilities62.py:965`) and takes the tunes for the map from the sliced line. On V26.1 at 20 GeV the sliced tunes are
368.21798 / 283.28768 against 368.225 / 283.29 in the parameter table and in the Twiss of the unsliced lattice:
dQx = -0.0070, dQy = -0.0023. Radiation does not change them. Map and lattice runs both use the sliced tunes.

Fixed in 44a683b4 (v23.3): after slicing the tunes are matched to the table with the arc families `k1f1`, `k1d1`; the start
check runs on the matched line.

## 23. Matched bunch longitudinally mismatched on the lattice

`bunch = 'matched'` used xpart linear matching: an upright (zeta, delta) ellipse with sigma_delta = sigma_z / |bets0|
at the start of the generating line. With one RF cavity the matched ellipse is upright only at the synchrotron waist,
half a turn of slip from the cavity. The map exit sits there; the lattice starts at ip_1, 33982 m of slip before it,
where alpha_s = eta d / beta* = 0.080 at 20 GeV, 0.035 at 45.6 GeV. Lattice runs start with a longitudinal quadrupole
oscillation: sigma_z +-4.3 % at 20 GeV (map +-0.6 %), damped in a few longitudinal damping times. Turn-averaged
sigma_z lattice / map - 1 = +0.45 % at 20 GeV without wake or ramp, of which 0.32 % is the observation point (both
measured on the step 6 E9 runs, V23_PLAN.md step 7).

Physical injection: the injected bunch is the linac bunch after the transfer lines, unmatched to the booster
(`bunch = 'unmatched'`). The injection point and the transfer-line optics are not modelled. `matched` is an
idealised start.
Fixed in v23.7 (e45a7b6, 28e938e): `matched` is built from the 6d W matrix of the generating line, with the same
draws on both origins, and the map starts at the lattice start (V23_PLAN.md step 7, B7f). Generated lattice
|alpha_s| 0.0773 against 0.0795 derived.


## 24. Lattice tapered at the energy of the optics file

`_set_line_param` tapered the lattice (`compensate_radiation_energy_loss`) with the reference particle of the optics
file, before setting the run energy. The taper sets `delta_taper` and the cavity `lag_taper` for the energy loss of
the file energy. Affected: runs whose energy differs from the file energy (V26.1 json 20 GeV: `energy_point`
extraction; toy json 5 GeV: the rung 2 table at 2.193 GeV). On the rung 2 ramp the lattice bunch sat at
zeta = -26.5 mm for the whole cycle (lag_taper -12.76 deg, predicted -26.6 mm), and the map, whose segment orbit terms
come from that lattice, carried 5 GeV orbit terms at injection. Bunch sizes at injection unchanged within the seed
spread. Fixed in v23.7: run reference particle set when the line is loaded (V23_PLAN.md step 7, rung 2 diagnosis).
The fix also moved the table check (`_check_table_vs_twiss`) to the run energy, where the table emittance is an
E^2 extrapolation: at W extraction (120 GeV) the lattice is 3.1e-3 above it through Jx, above the 1e-3 tolerance. The
check runs at the optics file energy again (rung 3 smoke, V23_PLAN.md step 7).

## 25. Map longitudinal equilibrium fixed to the RF of the parameter table

The map quantum excitation was a normal-mode emittance growth W diag(g) W^T, with W and eq_emit of the lattice at the
table RF. The longitudinal equilibrium emittance was then fixed, while the physical sigma_delta does not depend on
the RF. With k = Qs table / Qs actual: sigma_delta map / equilibrium = sqrt((1 + 1 / k^2) / 2). Affected: every map
run whose RF differs from the table, all map ramps included (booster Z: Qs top / injection 0.557, so k 1.80 and
sigma_delta 19 % low at extraction; B7b / B7e map runs). Toy rung 2: map 8.32e-4 at top against 1.0236e-3 (twiss),
lattice 1.0256e-3; predicted ratio 0.809, observed 0.813. Fixed in v23.7: the longitudinal excitation is a delta kick
projected on the synchrotron mode, variance 2 g / |P_z W^-1 e_delta|^2 (the quantum diffusion), equal to the previous
excitation at the table RF.

## 26. Map quantum excitation short of the lattice diffusion

The map gave each segment a delta kick projected on the synchrotron mode (issue 25) and a transverse W diag(g) W^T,
weighted by the segment share of the mode growth. Its linear equilibrium reproduces the mode emittances but not the
shape where damping is strong: at W extraction (120 GeV, damping 1.4 % per turn) sigma_z / sigma_delta 0.88 %
(untapered) and 1.09 % (tapered) below the lattice, from an own Lyapunov solve of both origins. Tracked rung 3:
map sigma_z -0.91 % and -0.77 %, 11 to 12 seed sd. Affected: every map run with quantum noise, most where U0 / E is
large (booster high energy). Fixed in v23.7 (29da1ab): each segment takes the lattice diffusion over the segment
(`segment_diffusion`); rung 3 sigma_z, sigma_delta, emit_x pass at both tapers (V23_PLAN.md step 7, rung 3).
Residual untapered: sigma_z / sigma_delta -0.054 % in the linear check, independent of the cut count.

## 27. Map RF phase without the lattice taper phase

`compensate_radiation_energy_loss` sets each lattice cavity's `lag_taper`; the map took its RF lag from the table U0
only. On a tapered lattice the map closed orbit then sits lag_taper / 360 x lambda_RF off the lattice, the same at
every point of the ring. W extraction (rung 3, tapered): lag_taper -0.013028 deg, predicted +13.562 um, observed map
closed orbit +13.562 um and tracked mean_z +13.3 um (-34.75 seed sd). Affected: map runs on a tapered lattice
(`TAPER` in the table or `--taper 1`), fixed energy and ramps (the lattice keeps lag_taper on top of the cycle lag).
Fixed in v23.7: the map RF lag adds the lattice lag_taper (voltage-weighted over the cavities), also on the ramp.

## 28. Map chromatic phase counted twice about the closed-orbit delta

Each map segment takes its phase advance from the 6d twiss with mean radiation (`dnqx[0]`), which holds the
chromatic shift at the local closed-orbit delta, then adds `dnqx[1] delta + dnqx[2] delta^2 / 2` with the particle's
full delta, derivatives taken about delta 0. The closed-orbit delta adds its chromatic shift a second time. W
extraction, untapered (3425943): every segment phase error equals the prediction within 4.3e-4 relative; one-turn
tune of the map about its closed orbit Qx -0.028, Qy -0.054 (default cuts), Qy -0.017 (8 cuts). The closed-orbit
delta reaches 7.1e-3 at W, outside the +-2e-3 chromaticity fit. Affected: every map run, most where U0 / E is large
(booster at W and above). The fix leaves the W map sigma_z, sigma_delta equilibrium and its cut dependence unchanged
(within 1e-8): those come from the z block (KNOWN_ISSUES 29). Fix in v23.7: each segment phase is expanded about its exit
closed-orbit delta (V23_PLAN.md step 7, rung 3).

## 29. Map longitudinal segment block off the lattice at W

The W map linear equilibrium misses the ring in sigma_z, sigma_pzeta by +0.095 / +0.149 % (default cuts) and -0.156 /
-0.102 % (8 cuts). Rebuilt from per-segment matrices (3426413), the lattice z block [4:6, 4:6] in place of the map's
brings both within 4e-6 of the ring at both cut sets; the z-x and x-z blocks have no effect. The slip slope taken at
delta 0 instead of the exit closed-orbit delta fails its 10 % criterion on the [4, 5] term; the observed values lie
between the predictions at the entry and exit deltas. Z extraction and toy: within 1e-5.
Affected: map runs where the closed-orbit delta along the ring is large (booster at W and above).
Cause (3427445, CRIANN qrad 3427820-21): the lattice energy loss depends linearly on the betatron coordinates
(quadrupoles radiating on the sawtooth orbit x_co = D delta_co), which places the x and z damping unevenly along the
ring (segment 3 anti-damps at W untapered); the map spreads the ring totals by loss share. Without quadrupole
radiation the lattice and map x damping placement agree (mismatch 0.272 to 0.0014); tapered W, no sawtooth, 0.0008.
Fixed in v23.7: a thin SegmentLinear after each map segment applies the lattice segment matrix times the inverse of
the map's, about the map closed orbit; the map noise root is transformed so the diffusion stays at the segment
exit. W c0, c8, W tapered, Z: sigma_x, sigma_z, sigma_pzeta within 1e-6 of the ring. Off in ramp runs (the matrices
depend on the energy) and without dispersion; ramp map runs keep this issue.

## 30. Map dispersion transform not symplectic, RF segment moves x

xtrack LineSegmentMap removes and adds the dispersion in x, px, y, py only (the zeta term is commented out
upstream, fixed in xtrack 0.118.0, #882), and applies its RF kick and energy increment between the two: the cavity
segment moves the physical x by D delta_change, where the lattice thin cavity keeps x. Toy map optics line
symplecticity 2.86e-3. Affected: every map run with dispersion. Fixed in v23.7: the main segment maps carry no
dispersion; thin DispersionShift elements before and after each apply the symplectic transform (with zeta); the RF
segment has none. Symplecticity 4.9e-6. The energy-change convention is reported upstream (xsuite/xtrack#983).

## 31. Map damps positions and not angles

xtrack LineSegmentMap damping_rate_x damps x only (damping_rate_px is separate, default 0); the map passed
damping_rate_x, _y only: right determinant, wrong optics. x-mode tune of the map off the lattice one-turn by
-1.47e-3 (W), -2.19e-3 (W tapered), +6.7e-5 (Z). Affected: every map run with radiation damping. Fixed in v23.7:
x, px (y, py) damped by the same factor exp(-rate share / 2), also on the ramp. x-mode tune error after: 3.6e-6
(W, equal to the lattice one-turn vs 6d twiss difference), 1.6e-8 (W tapered), 5.3e-8 (Z).

## 32. Map ramp damping with the partition of injection

`_set_ramp` scaled the map damping per turn from injection by E^3 (KNOWN_ISSUES 8), the partition numbers held at
their injection values. The lattice partition moves along the cycle: toy ring, tapered at injection, Jx 0.99225 to
0.98898, Jz 2.00778 to 2.01103 from 2.193 to 5 GeV. At top the map damped 0.33 % fast in x and 0.15 % slow in z
(noise-off runs CRIANN 3429398 lattice, 3429399 map: tau x 3181.4 / 3170.9, z 1564.6 / 1566.9 turns; twiss at top
3181.4, 1564.6; twiss at injection scaled E^3 3171.0, 1567.1), and sigma_z at top was 0.075 % large (measured
0.078 %, rung 2 top). Affected: every map ramp; size set by the partition drift of the lattice over the cycle.
Fixed in v23.7: the damping follows the lattice damping constants from the 6d twiss at the `_lattice_orbit` energy
nodes, scaled E^3 and linear in energy in between (interpolation error against twiss at the midpoints 3e-5).
The quantum excitation along the cycle: KNOWN_ISSUES 34.

## 33. Map ramp quadrupole radiation about a stale delta_co

`_set_ramp` scaled the `delta_co` of the map quadrupole radiation element (the centre of its cd (delta - delta_co)^2
loss) by E^3 from injection, while the map closed orbit follows the lattice orbit change (`_lattice_orbit`). Off the
orbit the loss has a part linear in delta, which damps z. Toy ramp at top: delta_co 8.65e-6 below the local map orbit
in every segment, map tau_z 1564.33 turns against 1564.56 with cd = 0 (one-turn eigenvalues; tracking, noise off,
CRIANN 3443203: 1564.31). At fixed energy the map damps z at the twiss rate (5 GeV, CRIANN 3443263: 3e-6).
Affected: every map ramp with quadrupole radiation, z damping only (-1.5e-4 at the toy top). Fixed in v23.7: delta_co
follows the map orbit change at the segment entrance; at top it equals the local orbit to 2e-8 and tau_z is
1564.562.

## 34. Map ramp quantum excitation scaled from injection

`_set_ramp` scaled the map noise root by E^2.5 (covariance E^5) from injection. The lattice diffusion departs from
E^5 along the cycle: toy ring, tapered at injection, at 5 GeV the horizontal mode diffusion is 2.0e-3 below E^5
(xtrack 2 eq_gemitt_x dc_x), and the segment form the map uses (kicks transported to the segment exit with mean
radiation, `segment_diffusion`) gives -2.6e-3 in x and -9.1e-4 in delta (the raw delta kick sum follows E^5 to 3e-8;
the rest is the damping of each kick inside its segment, O(U0/E)). The node optics also move (beta at the segment
exits), so the node covariance read in the map's fixed injection optics gives the wrong action diffusion (-8.1e-4
instead of -2.6e-3 in x). Predicted effect at the toy top: map emit_x 0.26 % and sigma_z, sigma_e 0.046 % large.
Affected: every map ramp with quantum noise. Overshoot cycles also interpolated their 45.6 GeV flat top between
`_lattice_orbit` nodes 3.9 GeV apart. Fixed in v23.7: `_lattice_orbit` computes `segment_diffusion` at every node
and carries it to the map optics in betatron normal form (keeps the action diffusion); every plateau of the cycle is
a node at its own voltage, and nodes run at the cycle energy of their turn. `_set_ramp` builds the covariance with
the coupling source (E^5, as the lattice) and the root sqrtm(C) u, u from xtrack's injection root, continuous along
the cycle. Checks (toy): R R^T = s^5 C at top to 1e-15; map action diffusion equals the node's own-optics value to
5 digits; tracking, 12 seeds paired with the previous map (CRIANN 3446337-48): emit_x -0.2574 %, sigma_z -0.0457 %,
each within 3.3e-6 of the prediction.

## 35. Map chromatic phase without the Montague boundary terms

`segment_chromaticity` gave each map segment the derivative of its phase advance with delta. The map optics at the
cuts do not follow delta, so the segment misses (A_exit - A_entry) / 4 pi per unit delta, A the Montague function
d alpha / d delta - alpha (d beta / d delta) / beta. Over a turn at constant delta the terms cancel and Q' is right;
where delta changes within the turn they do not. The lumped longitudinal wake (booster Z, N 1e10: <d delta>
-4.19e-5) holds an offset from the line end to the cavity: map dQy -2.98e-5, lattice -1.8e-6, 6D twiss of the
lattice with that loss -1.34e-6. Map r_y = -dQ/X 0.65 m above the lattice at 1e10 (rung 4, gap entered at e45a7b6).
Affected: every map run with a wake since e45a7b6, the tune shift from the longitudinal wake (and any delta change
inside the turn other than the closed orbit). Fixed in v23.7: the segment phase derivative takes the A terms at the
cuts, at their closed-orbit delta. First-order map dQ from the step equals the 6D twiss at the line end and at the
kick point (x, y to 5 %); map r_y within 0.09 m of the lattice at both wake positions (CRIANN 3453136-40).

## 36. Map optics at the wake kick fixed in delta

`LineSegmentMap` keeps beta and alpha at the cuts fixed in delta; only the phase follows delta. The wake kick at the
line end therefore acts with beta(delta_co) on the map, while a lattice particle sees beta_y(delta) = beta0 (1 + c1
delta + c2 delta^2), c2 = -768 (twiss4d scan, CHROMA 1 and 0) and -769 (tune of a thin quadrupole probe). Bunch
averaged at sigma_delta 0.985e-3: <beta_y> / beta0 - 1 = -7.4e-4, predicted lattice - map on the dipolar wake
beta_eff y -0.051 m at Q' = 2 and Q' = 0 (Q' part -0.0004 m); x: c2x -1654, -0.090 m predicted. Measured (r', 3
seeds): -0.048 +- 0.017 (Q' = 2), -0.025 +- 0.024 (Q' = 0); five tune estimators agree in sign. Three independent
reviews (theory, code, measurement), 2026-12-13, scratchpad `judges/`, CRIANN `~/fccee/scratch/v23_analysis/s10/judges`.
No line of code is wrong: a model omission, scaling with sigma_delta^2. Affected: every map run with the transverse
wake (tune shift 7.4e-4 low in y, about 1.6e-3 in x at Z 20 GeV). Proposed fix (A1): a thin element pair around the
wake on the map, normal-form frame to the off-momentum frame with beta(delta), alpha(delta) at that point (the fits of
`segment_chromaticity`) and back. Alternative (A2): kept as a stated systematic. The same omission applies to the IBS
kick and the coupling noise at the kick point (size: V23_PLAN.md step 10, study 1 option 1).

Fix A1 in 4d423b6: `ChromaticFrame` pair around the transverse collective elements at the map line end. Benchmark
2026-12-15 (CRIANN 3517069 to 3517110, R-0025): beta_eff y lattice - map -0.006 m at Q' = 2 (limit 0.037), +0.016 m at
Q' = 0. Runs without the transverse wake unchanged.

## 37. Segmented map does not conserve the lattice closed orbit, Qs, damping and equilibria

The map segments lumped the energy loss, the pzeta damping and the slip, damped about pzeta = 0, used 1 - r for the
damping factor, took the RF lag from the twiss energy loss and had no closed-orbit path term per segment. Each term
left an error that depends on the number of cuts N: booster 45.6 GeV map closed orbit -51.13 um against the lattice
-34.06 um (twiss) at the default cuts, Qs above the lattice by 8.4e-6 on the toy, tau_s short by up to 0.8 turn.
The map had no quadrupole radiation of off-axis particles, which moves the lattice bunch 2.1 um further.
Affected: every map run before e2d8e67 (mean_z, Qs, damping, equilibria), and the step 7 rungs F, 1 and the B7
runs read on it. Fixed in v23.7: e2d8e67 (damping about the lattice closed orbit, pzeta damping with the loss
after half the slip, factors exp(-r), lag from the table U0, a zeta shift per segment for the closed-orbit path,
correlated noise W diag(g) W^T per segment) and 62ae0e1 (quadrupole radiation of off-axis particles, HQ). Checked by
`tests/test_map_conservation.py` (toy, cuts 1 and 8) and by tracking: quantum off, booster mean_z -33.84 against
-33.73 um (old map -50.92), toy -0.08 against -0.03 um (old -35.56); quantum on with HQ, mean_z map - lattice
+0.04 um booster (limit 0.48), +0.11 um toy (limit 0.39) (V23_PLAN.md step 7, logbook 2026-11-30).

## 38. IBS kick strength depends on the particle count per MPI rank

xfields 0.25.8 `line_density` (`ibs/_kicks.py:143`) bins the particles of the calling rank between their own
minimum and maximum zeta, 50 slices, and scales each kick by the square root of that density.
`_BunchState._on_bunch` (`_classes/ibs_kicks.py`) corrects the intensity across ranks and nothing else: the
line density, and the bunch length, sigma_delta and emittances behind the coefficients, come from the rank's own
particles. The density-weighted mean <rho> sigma_z 2 sqrt(pi) that sets the mean kick variance depends on the
particle count per histogram: 1.00208 +- 0.00015 at 5000 particles, 0.99924 to 0.99937 at 20000 (400 Gaussian
samples, `envelope.py` `rho_bias`). A lattice run on 4 ranks (5000 each) and a map run on 1 rank (20000) differ by
0.27 % in IBS diffusion with the same physics. Size in study 1 test 1 (V23_PLAN.md): +0.041 % of the +0.060 %
lattice - map sigma_delta gap at the flat top, N 1e11. The bias of the per-rank moments is not measured.
Affected: every IBS run, and any comparison of IBS runs with different rank or particle counts (lattice check
R-0023, options 2 and 3). Proposed fix: the zeta range, the histogram and the moments reduced over all ranks
before the kick (allreduce), with a benchmark written first (V23_PLAN.md).

Fixed in 227eaab: `_whole_bunch` in `_classes/ibs_kicks.py` gives the xfields kick the intensity, moments and line
density of the bunch on all ranks. Benchmark (V23_PLAN.md, 2026-12-17): 1 against 4 ranks, coefficients 2.2e-16 and
line density identical (before 6.8e-2 and 2.9), laptop and CC image; tracking R(4e11) 1 - 4 ranks -0.0022 [-0.0066,
+0.0022] (CC 470658 to 470705). The bias with the total particle count stays (xfields binning). Approved
2026-12-18, tag v23.9.2.

## 39. Transverse wake 1000 times too strong

`xwakes.read_headtail_file` reads the dipolar columns as V/pC/mm (HEADTAIL convention); the HEB tables
(`heb_wake_total.csv`, `legacy/heb_wake_round_cu_30.0mm.csv`) are V/pC/m (`_inputs/upstream.yaml`,
`analysis_wake_comparison.ipynb`). The transverse wake was 1000 times too strong in every run with wake on v19
(`utilities60`), v20 (`utilities61`) and v21 before 6dbc0828 (2026-06-03, `dipole_x`, `dipole_y` times 1e-3). From v23.5
(7bf0dad6) one reader converts every column (`wake_table.read_wake_table`). v17 and v18 read wakes another way: not
checked. Found 2026-06-03, recorded here 2026-12-21.

## 40. Parameter table: mode labels w and h swapped

`Booster_parameter_table.json` (acc-models fcc-ee-heb, V26.1_inner_side, our `_inputs` copy) holds the 120 GeV
parameters under `w` and the 80 GeV ones under `h`. W runs at 80 GeV and ZH at 120 GeV. The code reads `d[mode]`
(`utilities62.py:525`), so every `MODE=w` run used the ZH parameters and every `MODE=h` run the W ones. Each run is
consistent with its energy; its label is wrong. Affected: the step 7 "W extraction" point (`MODE=w
ENERGY_POINT=extraction`, 120 GeV), issue 29 ("at W" means 120 GeV), any W or H result. Upstream issue
acc-models/fcc/fcc-ee-heb#3 (2026-07-30, open) reports the swap from V24 on, V26.2 included. The v26_2 table of the
impedance budget repository (`Booster_parameter_table_corrected(1).json`) has w at 80 GeV and h at 120 GeV. Found
2026-12-21. Ground truth: the V26.1 energy ramps of acc-models fcc-ee-heb (branch Energy_ramps,
`energy_ramps/results_{WW,ZH}mode_V26_1_inner_side.pickle`) reach 80.8 GeV for WW and 121.2 GeV for ZH; the
upstream tables of V26.1_inner_side and V26.2_inner_side are identical and keep w = 120 GeV, h = 80 GeV, RF 800 MHz
in every mode.

## 41. Wake tables on the 0.030 mm grid filter the short-bunch resistive wall

`rf_scaling.py` writes every table on the grid of the upstream total wake (`W_total_long.txt`, 0.030 mm), including
the tables with the resistive wall at 0.2 and 0.1 mm, whose sources are on 0.003 mm (impedance_investigations
`data/short_bunch`, `data/wall_variants`). xwakes interpolates the table linearly at the slice spacing
(`ComponentFromArrays.function_vs_t`), which filters a density ripple at k by about sinc^2(k ds / 2). Study 3
phase M (CC 907059, run image): with the 0.1 mm table the response error at k = 1 / sigma_w is 7.5e-3 at 8000
slices and 7.7e-3 at 15000 (2.9e-2 at k = 2 / sigma_w), against 9.0e-4 with the same model on 0.003 mm; at 0.2 mm
and 2000 slices 4.9e-3 against 3.2e-3. The slice count cannot remove it. Affected: the 0.1 mm step (903531 to
903536) and the 0.2 and 0.1 mm cells of the wall matrix (904510 to 904536, 906020 to 906055); the 0.4 mm tables
carry 13 grid points per sigma_w (1.9e-3 at k = 1 / sigma_w, below the slice term at 2000 slices). Size in sigma_delta
not known. Found 2026-12-25.

Instrument: `rf_scaling.py --grid rw` writes the same model on the grid of the RW source files (`*_grw.csv`): at the
upstream points it equals the production table to 4e-16 of the peak; loss and kick factors of 4 to 0.5 mm bunches
agree to 7e-6. Proposed fix: `rw` as the default grid. Benchmark (V23_PLAN.md study 3, T1): the fine-grid tables
against the production tables at 0.2 and 0.1 mm, same slices and seeds; the fix and its tag after approval.

Benchmark result (2026-12-27, T1, CC 923753 to 923770, 1e11, last 2000 of 61000 turns, 3 seeds): fine-grid
against production table, sigma_delta +1.14 % (seed noise 0.13 %) at 0.1 mm and 9.48 um slices; -0.07 % (0.33 %)
and -0.23 % (0.20 %) at 0.2 mm (37.93 and 18.97 um). The production arm has the turn-0 window (KNOWN_ISSUES 42),
T1 +-20 sigma_z; that difference alone gave -0.12 % at 0.2 mm (B42b) and was not measured at 0.1 mm, 1e11.

Fixed in v23.9.7 (e06c703, approved 2026-12-28): `rf_scaling.py` writes on the RW source grid by default (file names
end in `_grw`); `--grid upstream` gives the 0.030 mm grid. Tables rebuilt with the new default
(`heb_wake_rf800_ref_rw0.2_grw.csv`, `_rw0.1_grw.csv`) and with `--grid upstream` (`_rw0.2.csv`, `ref.csv`) are
bit-identical to the files in the repository. The existing 0.2 and 0.1 mm tables and the runs made with them
are not regenerated: a rerun of those cells uses `_grw` tables.

## 42. Wake window from the turn-0 extremes; particles outside get no kick, uncounted

`_set_wake` set the slicing window once, from the extreme particles of the turn-0 bunch extended by half their span
on each side (`--wake_margin 0.5`). The window then depends on the seed and on the macroparticle count (extremes
near 4.9 sigma_z at 1e6): +-36.7 to +-39.5 mm at sigma_z 3.94 mm, 9.3 to 10.0 sigma_z. The damper uses the same
window. Particles outside get no wake or damper kick, and nothing counted them. Study 3, last checkpoint
(`v23_analysis/s3wake/rw01/window.py`): the 0.1 mm table at 2.5e11 has 1.5 to 1.8 % of the particles outside
(903534 to 903536, sigma_z 15.4 mm), NEG 300 nm at 0.1 mm and 1e11 0.11 to 0.14 % (906044 to 906046, 906053 to
906055), the 0.2 mm table at 2.5e11 5e-6 to 8e-5 (821996 to 821998); 1e11 runs on the NEG 150 nm tables none.
Resumed runs keep the turn-0 window (the seeded bunch is rebuilt before the checkpoint is loaded). Found
2026-12-26.

Fix on v23: the window is +-`--wake_window` (default 20 from fix A, 10 in v23.9.4) times the matched sigma_z, the same for every seed and
macroparticle count; `bunch/f_out_window` records the fraction of the particles alive outside it, per turn, and the
job prints one warning when it passes 1e-4. The summaries tag wake and damper runs without `f_out_window` (and
those above 1e-4). `--wake_margin` and `WAKE_MARGIN` are replaced by `--wake_window` and `WAKE_WINDOW`. Check:
`tests/test_stats_losses.py` (f_out_window against numpy, 23 to 26 % outside, exact). Benchmark: V23_PLAN.md
study 3: B42a pass; B42b late state unchanged (sigma_delta -0.12 %, seed noise 0.24 %), up to 8.8e-5 outside
during the injection transient; B42c (+-20 sigma_z, 0.1 mm, 2.5e11) at most 2e-6 outside, late sigma_delta -0.46 %
against the turn-0 window. At 2.5e11 the bunch lengthens past +-10 sigma_z
(f_out_window 1e-3 to 1e-2 by turn 2000, B44b); fix A (e6da99b, v23.9.5, B42d pass, approved 2026-12-27): default window +-20 sigma_z
with 1000 slices (same default width). Fix C (c02c8b6, v23.9.6, B42e pass, approved 2026-12-27): `--wake_dz` / `WAKE_DZ`, the
slice width [m], replaces the slice count; the count covers the window and the window grows to count * dz.
Default width (v23.9.8, f79e779, T1 and B42f pass, approved 2026-12-28): the smallest bunch length of the wake potentials of the table over 5.3 (`wake_table.default_dz`: header key `wake_sigma_m`, else sha256; an unknown table is refused); WAKE_DZ stays required with the damper and no wake; a following window
(B) as fallback.

## 43. Turn-by-turn monitor 240 B per particle-turn; undersized jobs killed after setup

`xt.ParticlesMonitor` records the 32 per-particle fields of `xt.Particles` every turn: 240 B per particle-turn in
xtrack 0.98, 24 GB per node at 1e6 particles and chunk 100, 96 GB at 4e6. The three 4e6 runs of study 3 T2 at
64 GB (CC 907256 to 907258) were killed out of memory at the first tracked turn, 15 to 18 min after the start,
and not resubmitted (no progress); at 128 GB they run (908439, 908440, 908442). Measured beyond the monitors on
a 4-rank node: 7.6 GB at 1e6 (821996), 19 to 29 GB at 2.5e5 (907253 to 907255). Found 2026-12-26.

Mitigation on v23: `check_monitor_memory` refuses the run before the setup when the monitors plus 24 GiB exceed
`SLURM_MEM_PER_NODE` (1e6 at 64 GB passes, 4e6 at 64 GB is refused, 4e6 at 128 GB passes). The unused
`estimate_memory_per_particle` and `calculate_chunk_size` (6 fields assumed) are removed. Fix: record only the
used coordinates (`code/MONITOR_REFACTOR_PLAN.md`, deferred by the user until the production runs end).

## 44. Injection centroid transient at high intensity: the matched bunch starts away from the stable point with wake

The matched bunch is built around the closed orbit with synchrotron radiation and without wake (`zeta` 0). With the
wake on, the centroid oscillates after injection: 0.2 mm table at 2.5e11 (821996), `mean_z` from -5.7 to +27.7 mm
with the synchrotron period (about 30 turns), late mean 9.7 mm; 0.1 mm table at 2.5e11 (903534) late 7.0 mm; 1e11
peaks 13 to 14 mm (903531, 821993). The bunch head (`mean_z` + 3 `sigma_z`) reaches 56 to 70 mm, outside the
+-38 mm windows of the margin 0.5 runs (42). With a +-76 mm window (study 3 T3, 907259 to 907261) sigma_delta over
turns 2000 to 15000 is 2.58 to 2.69e-3 against 3.04 to 3.16e-3 at +-38 mm; the last 2000 turns agree within the
seed noise (7.8 %). Found 2026-12-26.

Cause (V23_PLAN.md study 3, issue 44): the wake takes U_w = k_loss N e per turn, 4.5 to 11 MeV late and 8.4 to
21 MeV for the matched 3.94 mm bunch, against U0 1.31 MeV; with the RF lag set for U0 the stable point moves to
zeta_s = [asin((U0 + U_w) / V) - asin(U0 / V)] / k_rf toward the head. zeta_s from the wake loss of the final
bunch matches the late mean_z within 0.18 mm in the four runs checked; without wake mean_z is 0.000 mm. The
bunch lengthens in the first turns, k_loss falls and the centre moves during the first swing.

Fixed in v23.9.4 (approved 2026-12-26): `--bunch equilibrium` (`BUNCH=equilibrium`, origin map) starts the matched
bunch with the line density of the RF and wake equilibrium (Haissinski, `_classes/haissinski.py`; the wake energy
change by convolution with the Green function taken from one pass of the production wake element, Anderson
iteration), delta and transverse as `matched`. Injection errors apply on
top of any start: `--jitter_l` (zeta, in units of the configured sigma_z; was the std of the generated bunch),
`--jitter_t`, and `--jitter_d` (energy, in units of the table sigma_delta, new). The summaries tag wake runs not
started from the equilibrium. Check: `tests/test_haissinski.py`. Benchmark (V23_PLAN.md study 3): B44c pass
(injection error amplitude within 0.41 % of sigma_z), B44b 1e11 pass (centroid amplitude 2.9 % of the matched
start); at 2.5e11 the bunch stays at the equilibrium for about 25 turns, then the microwave instability
lengthens it (16.9 %, accepted). Late-state comparison L44 (917374 to 917382): sigma_delta and sigma_z from the two starts agree within seed noise at 1e11 and 2.5e11; emit_x at 1e11 differs by +27.9 % (noise 15.1 %) on a sawtooth signal, FAIL as written (V23_PLAN.md study 3).


## 45. Turns before a non-finite stop not written

A run that stops on non-finite coordinates says "turns up to N written", and its output file holds no turn
since the last write: D3 of study 3 (983870 to 983873) stopped between turns 400 and 500 with
`output_combined.h5` holding the inputs only and an `output_combined.h5.tmp` cut short. Found 2026-12-28.

Cause: at the stop every rank calls `_write_turns` and raises. Rank 0 alone writes the file; the other ranks
return from the gather, raise, and `run_simulation.py` aborts the communicator while rank 0 still writes
(error files of ranks 1 to 3 only in the run state of 983870).

Fixed in v23.9.9 (approved 2026-12-29): `_write_turns` ends with a barrier, so no rank leaves it before rank 0
has replaced the file. Benchmark B45 (992051, rerun of 983870): pass, 400 turns in the file, equal to the
400-turn run 984140 bit for bit (V23_PLAN.md study 3).

## 46. Wake applied in one kick per turn: the late state depends on the table smoothing through the one-kick map

At 1e11 the late sigma_delta doubles from the 0.4 mm to the 0.2 mm wake table (0.730e-3 to 1.519e-3, tracking, 1e6
macroparticles). The Vlasov-Fokker-Planck solver on a grid (study 3, no macroparticles) reproduces it with one
kick per turn (ratio 2.09) and loses it when the wake is applied in 4 or 16 kicks per turn with the slip between
them (ratio 1.09 and 1.04; sigma_delta over turns 30000 to 61000 0.86e-3 and 0.89e-3 at 16 kicks, both tables in
sawtooth bursts). The step is a property of the one-kick map. At 0.4 mm the distributed ring gives 13 to 17 % more
sigma_delta than one kick. Found 2026-12-29 (solver V2, 927024 to 927027). Limits: one solver, 1e11, grid check above
one kick running (979505); not yet shown in tracking.

Candidate cause (r3 of study 3, not shown): the slip of a particle in one turn exceeds the smoothing length of the
table, so one kick per turn samples a wake structure the ring would average.

Open: tracking with the wake split along the map (V23_PLAN.md study 3, T46).

## 47. On the map, the plane without transverse wake damps faster while the other plane is blown up

With the longitudinal wake and dipole_x only (1e11, 0.2 mm table, map), emit_y falls with an e-fold 3.5 % below
radiation (14715 turns against 15244; longitudinal wake only: -0.04 %); emit_x in the mirror arm falls 1.3 to
1.4 % faster. The difference starts when the other plane blows up. Found 2026-12-28 (study 3, D2: 980298 to
980301). Not the cross amplitude detuning: unchanged with det_xy, det_yx at zero (D4, 992053, 992055: -3.53 %).

Cause: the quadrupole radiation term of the map (step 7, `QuadRadiationLoss`). A particle of actions J_x, J_y
loses K (S_x J_x + S_y J_y) more per turn with the photon along the motion, so both planes damp faster by
K (S_x emit_x + S_y emit_y) / E0 per turn: 3.13e-4 of the radiation rate per nm of emit_x, 2.27e-4 per nm of
emit_y (S_x 182.4, S_y 132.0, I2 5.824e-4 1/m). With no free parameter this gives the measured gaps within 0.98
to 1.07 in seven runs (E47, E47b, D2 both planes); with the sums at zero the gap goes from -0.433 % to +0.018 %
at turn 1999 (E47c, 1000079, 1000080). Ruled out before: cross detuning (D4), ChromaticFrame pair (E47),
dispersion terms and segment matrices, quantum excitation (E47b).

The term is in the map by design: no defect of the code path. Open: the transverse damping at large action was
not part of the step 7 benchmark against the lattice (energy loss and longitudinal plane only).

## 48. After a particle loss, later chunks count the lost particles again in the turn-by-turn statistics

The turn-by-turn monitor is created once and reused for every chunk (`_track`). xtrack writes a row only for a
particle that is tracked, so the rows of a lost particle keep the previous chunk: state above zero and old
coordinates. `_compute_statistics` then counts it as alive. Seen 2026-12-29 (LQ47, lattice, 1015750): 45 % of the
bunch is lost in the first 20 turns; n_alive reads 50000, 49158, 45502 at turns 100, 101, 102, equal to turns
0, 1, 2, and emit_x returns to 124 nm at turn 100 against 45 nm at turn 99.

Extent (toy line, 2026-12-30): a particle lost in the first chunk comes back at the in-chunk turns before its
loss, in every later chunk. A particle lost in a later chunk is counted at every turn of every later chunk, with
frozen coordinates: n_alive does not show the loss at all. The "Survival" line of the log was Rank 0 only.

Affected: n_alive, the moments and the emittances of any run with losses, from the chunk after the first loss.
Runs without loss are not affected. In stored runs, n_alive below its start value shows first-chunk losses only;
later losses are seen in the checkpoint particles or the Rank 0 survival line of the log.

Fix (approved 2026-12-30): the state rows of the reused monitor are set to zero before each chunk; the survival
line counts all ranks. Benchmark B48 (V23_PLAN.md study 3; lattice at 120 nm, 9163 of 20000 lost
before turn 84), 2026-12-30: with the fix n_alive never increases and equals the count taken from the particle
object at 300 of 300 turns; chunk 100 and chunk 50 give the same n_alive, emittances, sizes and centroid over the
250 turns the chunk-50 run reached (it stopped itself at the 30 min margin of the 1 h queue); a map run without
loss is identical to its stored partner in all 16 bunch datasets; the unfixed code fails (n_alive back to 20000
at turns 100 and 200, 168 of 300 turns wrong). The chunk-50 run again with a 2 h limit (1031746): all 16 bunch
datasets identical to chunk 100 over the 300 turns. B48 passes; v23.9.10. Open: list of the stored runs with
losses.

Samples and per-particle tunes (56e7a0d, approved 2026-12-30): the phase-space samples of a lost particle
are NaN from its loss on, and a sampled particle lost in a chunk gets no tune (NaN) for that chunk and the next
ones. Before, the samples held zeros then a repeat of the first chunk, and the tunes were computed on those rows.
Benchmark B48b (CC 1050885, 1050886, flash): NaN exactly where the particle object gives the particle lost
(451842 sample entries, 1854 of 4000 tune rows per chunk), the other samples and the 16 bunch datasets
bit-identical to the run before the change, a map run without loss identical to its stored partner with no NaN,
the notebook limits finite; the code before fails the first criterion. B48b passes; v23.9.11.

## 49. Results differ in the last bits between processors with and without AVX-512

The same commit, seed and inputs give bunch statistics that differ between two sets of CC nodes: from the
float32 resolution at the first turns to 4.9e-7 in emit_x at turn 4000 (C47c, 2026-12-30), and 7e-5 in emit_x
by turn 100 on a lattice run with IBS (B49 control). Runs repeat exactly within a set. Cause (E2, 2026-12-31):
the sets are processors with AVX-512 (EPYC 9335, 9745) and without (EPYC 7453, 7302). numpy 2.3.5 selects
AVX-512 code for exp, log, tan, arctan and power where the processor has it, and the OpenBLAS bundled with
numpy and scipy (0.3.30, DYNAMIC_ARCH) selects its kernel by processor (np.dot). Both round the last bit
differently. sin, cos, sqrt, sum, the C library and the compiled tracking kernel give the same bits on the 7
nodes probed; library versions are identical.

Affected: any comparison bit for bit, or below the growth of a rounding difference along the run, between runs
on the two sets. No physics result: the differences are rounding. Stored runs are not redone; the node of a run
is in its job log.

Fix (approved 2026-12-31): on x86_64, `_job_env.sh` exports `NPY_DISABLE_CPU_FEATURES` with the nine AVX-512
dispatch names of the image's numpy and `OPENBLAS_CORETYPE=Haswell`. Benchmark B49 (V23_PLAN.md study 3;
CC 1063249 to 1063254, ccwslurm0155 with AVX-512 against ccwslurm0314 without): with the variables the six
functions give the same hashes on both nodes, equal to the values without AVX-512; the other hashes and the
tracking are unchanged; a lattice run (2e4, 100 turns, no wake, seed 1) gives 16 of 16 bunch datasets bit for
bit between the two nodes, where the control without the variables differs in 14 of 16; on the node without
AVX-512 the run is bit-identical with and without the variables. B49 passes; v23.9.12. From this tag, runs on
AVX-512 nodes differ in the last bits from earlier runs on the same nodes. Not covered: other processor
classes and sites (tested on two classes at CC), runs with wake, the map. The x86_64 guard was added after
the benchmark (the Haswell kernel name means nothing on ARM); on x86_64 the exports are the ones tested.
