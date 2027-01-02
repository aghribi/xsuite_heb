# V23: correctness release

Approved 2026-11-10.

v23 fixes the errors found by the audit of 2026-11-09/10 (v22.37), one step at a time, and flags then
redoes the data and results they affect. No new physics study starts on v23 before step 8.

## Rules

- Branch `v23` from `v22` at `v22.37`; tags `v23.N`. `v22` gets only `KNOWN_ISSUES.md` updates (same file on
  every affected branch, as now).
- One step = fix commits + benchmark jobs + reading + approval + tag. The next step starts after approval.
- Each benchmark is written down before it runs: question, configuration, metric, pass criterion, seeds.
  A pass criterion is derived or taken from a checked source; a seed spread is 3 seeds unless stated.
- A fix that changes results says so in its commit title, gets a `KNOWN_ISSUES.md` entry and a
  `summarise.py` detection rule in the same step.
- Heavy runs on the sites (CC first, free); local runs only for unit-scale tests.
- No GPU work before step 7 is approved: it touches the same wake, damper and monitor code.
- Stopping rule (user, 2026-12-11, after step 7): a precision target comes from a downstream effect size,
  written before the runs. The seed count follows from the measured seed sd, the cost from it, against a
  core-hour cap set in the design. Over the cap: close with the interval. A result "consistent with 0,
  unresolved" adds seeds only when a named mechanism predicts a gap above the current half-width.

## Issue list

Numbers continue `KNOWN_ISSUES.md`. Severity from the audit.

| # | Issue | Sev. | Affected runs | Step |
|---|---|---|---|---|
| 9 | Wake and damper built per rank with N / ranks; ranks pooled as one bunch | crit. | wake on, more than one rank (`metadata/mpi_size`) | 4 |
| 11 | Longitudinal wake sign inverted (table k < 0 against the xwakes loss convention) | crit. | all wake on | 5 |
| 12 | Wake table normalised to <beta>, applied at the local beta of the kick (map 0.67 / 0.87 of nominal, lattice/map 1.97 / 1.20) | crit. | all wake on | 6 |
| 13 | Lattice ramp: RF lag fixed at injection, stable zeta drifts to +38 mm, wake window +-39 mm | crit. | lattice ramps (none with wake on record) | 7 |
| 14 | Resume drops turns without check (`utilities62.py:2860-2886`), live file overwritten, completed runs can resume, tail duplicated | crit. | 25 of 401 completed runs on CC (turns != n_turns), April to July 2026 | 1 |
| 15 | Resume after a hard kill fails (`h5clear` absent, main file left open); resubmit has no progress check (80 failed jobs); `WALL_TIME=86400` hardcoded; checkpoint write not atomic; code and input hashes not compared | major | every timed-out job | 1 |
| 16 | IBS kick not at minimum Hx (Hx 6.47e-5 at s = 720.4 m, ring min 1.2e-10; `idxmin` on signed dx); map omits dpx | major | all IBS runs; lattice emit_x growth 14-16 % above map | 3 |
| 17 | Vertical coupling ignored: table `COUPLING` = 0.002 unused, `coupling = 0.01` hardcoded as "not in table" (`utilities62.py:362`), `2e-3` hardcoded (`:390`), py noise from the uncoupled Twiss `eq_gemitt_y` (`:1322`). Flat-top emit_y 1.5e-16 m against 2.38e-13 m in the table | crit. | all runs with SR; ramps most (IBS at flat top) | 2 |
| 18 | MPI: an exception on one rank desynchronises collectives; `valid_data` can drop a rank; gather fallback writes to `code/` without job id | major | none known | 1 |
| 19 | Analysis: mode-0 reference at lowest N; second-half fit misses saturation; levels 2e-4, 1.05, 1.0 not derived (1.0 set after results); `output_live.h5` ignored; `VERSION` not bumped for 5-10; `has_code` reads the last job only | major | R-0002 to R-0009, views | 8 |
| 20 | Map model omissions: dpx (fixed in 16), ddQ (54 % of the linear shift at 3 sigma), quadrupolar wakes, space charge frozen at the injected beam, fixed wake window (2.9 % outside at 2e11) | major | map runs | 9 |
| 21 | Minor: emit_s uncentred; PA31 V[0] 9 %; file phi_s vs (U0+dE)/V; 511 keV kinetic vs total at turn 0; jitter_t 1.98x on map; `correct_trajectory` no-op; `chromaticity=0` ignored on lattice; damper gain 1/310 unsourced; 800 MHz reference file 1 %; IBS `default_rng` unseeded; lost particles kept in statistics; table `NORM_EMITTANCE_Y_EXTRACTION` (z) 3.7e-11 inconsistent with EQ x 0.002 | minor | various | with the step that touches the code, else 9 |
| 22 | Slicing lowers the tunes: 368.21798 / 283.28768 against 368.225 / 283.29 (dQx -0.0070, dQy -0.0023); map and lattice use the sliced tunes | major | all runs | 3 |

KI 9 text is corrected in step 0: managed runs record `mpi_size`, so affected runs can be identified.

## Steps

### Step 0: flag the data (no physics change)

- `KNOWN_ISSUES.md` entries 11 to 21 on v17 to v22 and v23.
- `summarise.py`: one detection rule per issue from the run data (wake, origin, ramp, IBS, `mpi_size`,
  `turns` vs `n_turns`, `n_jobs`, code commit); `VERSION` bump so every run is tagged again; run on all
  four sites (cc, criann, lxplus, jeanzay).
- `_journal/RESULTS.md`: R-0002 to R-0009 marked withdrawn, with the issues that void them. Text kept.
- Studies `v22_*`: flagged in their yaml; the cancelled v22.35 sweep excluded.
- Run folders stay where they are. Nothing deleted.
- Check: counts of tagged runs per issue and site, compared with the audit counts.

### Step 1: run integrity (14, 15, 18)

- Resume continues from the last turn written to disk; turn index stored, not inferred from position;
  completed runs refuse to resume; atomic checkpoint (write then rename); hashes compared on resume.
- Hard-kill recovery without `h5clear` or with it in the image (decided in the step from the HDF5 version
  in the image).
- Resubmit only on progress (last turn increased); `--time`, `--mem` passed through; wall time read from
  the scheduler, not hardcoded.
- Rank exceptions abort all ranks; fallback dump to the run folder with job id.
- IBS random kicks reproducible from the run seed (see open questions): xfields 0.25.8 draws them from
  `nplike.random.default_rng()` with no seed at every call (`ibs/_kicks.py:432, 717`), so an IBS run
  differs between two runs with the same seed. Checked 2026-11-11 on the pinned source. The v22.17 seed
  check (bit-identical, jobs 62377048/49) had IBS off. The RNG state per rank goes in the checkpoint
  with the particles (`_rng_s1..4` already travel in `to_dict`).

Benchmark, written 2026-11-11 before any fix. CC, `submit_tmci.sh` / `submit_ramp.sh` through
`tools/xsh-submit`, all on the step 1 commit.

- Question: does a run interrupted and resumed give the same data as the same run uninterrupted?
- Configuration: 4 ranks, `SEED=1`, SR and IBS on, wake and damper off (step 4 changes them).
  Case M: map, ramp on, hold4s cycle. Case L: lattice, ramp on, hold4s cycle. Particles and turns sized
  so one run takes about 30 min, from the v22.37 benchmark timings; checkpoint interval 300 s.
- Runs per case:
  (a) reference, uninterrupted;
  (b) SIGKILL to all ranks between two checkpoints, resubmitted by the resubmit hook;
  (c) wall time shorter than the run (`--time`), so the timeout path writes the checkpoint;
  (d) (b) twice in the same run.
- Code-path checks, one run each, map case:
  (e) resume of a completed run: refused, data unchanged (sha256 of the file before and after);
  (f) resume with a changed input file: refused with the hash difference named;
  (g) checkpoint truncated on disk: the previous one is used, or the run stops with an error; never a
  silent restart from turn 0;
  (h) exception raised on rank 2 at a set turn: all ranks exit non-zero within 60 s, no hang, dump in
  the run folder with the job id;
  (i) resubmit after a crash with no new turn on disk: no resubmit, reason in the log.
- Metric: every dataset under `bunch/` and the turn index, compared bit by bit with (a) (`h5diff`
  with no tolerance); number of jobs per run from `sacct`.
- Pass: (b), (c), (d) bit-identical to (a), turn index 0 to n_turns - 1 with no gap or repeat, one
  resubmit per interruption; (e) to (i) behave as stated. One seed: the test is exact equality, a
  seed spread does not apply.
- Fail on any differing bit. Each difference is explained before a fix, no tolerance added.

### Step 2: vertical coupling from the table (17)

- Vertical equilibrium emittance = `COUPLING` x horizontal equilibrium emittance of the turn energy, on map
  and lattice. Map: py noise from it. Lattice: method to choose (see open questions).
- Remove the hardcoded 0.01 and 2e-3.
- Benchmark: SR only, full cycle, both cycles, map and lattice, 3 seeds. Pass: emit_y at flat top
  2.38e-13 m and at 20 GeV 0.002 x 2.29e-11 m, within the seed spread and 2 %; emit_x, sigma_delta
  unchanged from v22.37 (track/model 0.997 to 1.009).

Design, proposed 2026-11-12, before any fix (not approved).

- Lattice method, proposal: a vertical noise element at the kick point, the same model as the map:
  py noise amplitude sqrt(2 eps_y,eq r_y / beta_y), eps_y,eq = `COUPLING` x Twiss eq_gemitt_x, following
  the cycle as E^2.5 with the map functions. The table gives the ratio only, not its source (betatron
  coupling or vertical dispersion); a skew-quadrupole knob needs a placement and a source that no input
  sets, tilts the beam and lowers emit_x by 1/(1 + 0.002). Map and lattice with the same model keep their
  difference a lattice effect. Alternative on request: the skew knob matched in Twiss, compared at
  Twiss level on the laptop.
- Twiss, V26.1 lattice, 20 GeV (laptop, pins, 2026-11-12): eq_gemitt_x 2.294e-11 m, eq_gemitt_y 1e-46 m
  (no vertical source), emittance damping time 4.61 s in y, partition numbers 1.000 / 1.000 / 1.999.
  Scaled E^2: eq_gemitt_x 1.1924e-10 m at 45.6 GeV, table 1.1923e-10. Targets: eps_y,eq 4.588e-14 m
  at 20 GeV, 2.385e-13 m at 45.6 GeV.
- Map: py noise from eps_y,eq + Twiss eq_gemitt_y, so map and lattice carry the same sources.
- Code: `COUPLING` read from the table; `epsny_eq` (recorded in `inputs/`) from it; KNOWN_ISSUES 17,
  `summarise.py` `COUPLING_FIX`. Commented-out code in `utilities62.py` (about 30 blocks) removed first,
  separate commit, no physics change.
- Question: does emit_y relax to `COUPLING` x eq_gemitt_x of the turn energy, on map and lattice, with
  emit_x and sigma_delta unchanged?
- Instrument: moment equation d eps_y / dt = -(2 / tau_y(E)) (eps_y - eps_y,eq(E)), tau_y ~ E^-3,
  eps_y,eq ~ E^2 from the 20 GeV Twiss, integrated over the cycle from the injected emittance
  (not tracking). Script `code/bench_coupling_compare.py`, reused at steps 3 and 7.
- Runs, CC, SR only (wake, damper, IBS, space charge, jitter off), 3 seeds:
  M1 map, `cycle_Z_v261_hold4s`, 200000 particles; M2 map, `cycle_Z_v261`, 200000 particles;
  M3 map, 20 GeV flat, 230000 turns (69 s, 15 emittance damping times; the injected emit_y is
  1100 times the equilibrium); L1 lattice, `cycle_Z_v261_hold4s`, 20000 particles, layout from a
  300-turn pilot. Lattice on the hold cycle only: the cycle without hold runs the same code, and
  25287 lattice turns cost about 41 h at 4 x 28 cores (v22 pilot, 5.8 s per turn).
- KNOWN_ISSUES 13 (lattice RF lag) is open in L1: it shifts zeta, not the transverse plane, wake off.
- Metric: emit_y / moment equation in 0.1 s windows; flat-top emit_y, mean over the last 1 s of the
  hold (2.6 damping times), against 2.385e-13 m; M3 mean over the last 2 damping times against
  4.588e-14 m; emit_x and sigma_delta / moment equation as at v22.37.
- Pass: 3-seed means within 2 % of the targets at flat top (M1, L1) and 20 GeV (M3); every window of
  M1, M2, L1 within 2 % of the moment equation; emit_x and sigma_delta in 0.997 to 1.009 of their
  moment equation. 2 % is the plan level; the statistical error per seed is 0.3 % (map) and 1 %
  (lattice) per sample, less on window means.
- Fail: any of the above. A difference is explained before any change; no level moved after reading.
- Approved 2026-11-12, with start checks (user): table and lattice from the same upstream repository
  and branch (provenance.json); unsliced lattice Twiss against the table within 1e-3 (C, alpha_p,
  eq_gemitt_x relative; tunes absolute), measured 7.7e-5 at most on V26.1. Commits 0e16dde (comments
  removed), 2b84d85 (checks), 70a9c0cc (coupling). Scripts `submit_coupling_bench.sh`,
  `bench_coupling_compare.py`.
- Details fixed before submission, approved 2026-11-13: no lattice pilot (the step 1 lattice runs measured
  2.7 s per turn on 4 x 28 cores on this code path: L1 about 19 h); sigma_delta compared at the
  equilibrium windows (M1, L1, M3) with the Twiss value scaled with E, not with a model over the ramp
  (the RF program changes sigma_delta, outside this model); the emit_x range applied to every 0.1 s
  window; M2 judged on windows only (0.1 s at flat top).
- Finding while checking: Teapot slicing of the code lowers the tunes of the V26.1 lattice by
  0.0070 (x) and 0.0023 (y) from the table (368.225, 283.29); map and lattice both use the sliced
  tunes. KNOWN_ISSUES 22, fixed in step 3 (2026-11-13).
- Map runs read 2026-11-13 (CC jobs 63785459 to 63785468, `bench_coupling_compare.py`): emit_y passes
  (equilibrium / target 1.0013 +- 0.0016 on M1, 1.0010 +- 0.0017 on M3; windows within 0.6 % of the
  model; sigma_delta within 0.2 % of Twiss). M1 and M3 FAIL on the emit_x range as written: lowest
  window 0.9935 (M1 seed 1, 45.6 GeV flat top), 0.9966 and 0.9969 (M3). The lowest windows sit in
  equilibrium, not on the ramp; the window scatter (std 0.0014 to 0.0024) is of the order of
  1/sqrt(N) = 0.0022 at 2e5 particles. The range 0.997 to 1.009 is an observed range of v22.37 runs,
  not derived, and cannot hold at the 2e4 particles of L1 (1/sqrt(N) = 0.007). Criterion decision open.
- Check of the noise scaling, before the criterion decision (written 2026-11-17, before running).
  Question: does the scatter of the 0.1 s windows of emit_x / model at equilibrium scale as
  1/sqrt(N) in tracking? Sampling alone gives std x sqrt(N) = 0.96 to 1.04 for N = 2e4 to 2e5
  (400 draws of N Gaussian particles). Runs: M3 at N = 2e4 and 5e4, seeds 1, 2, 3
  (`submit_coupling_bench.sh noise`), with the M3 runs at 2e5. Metric: std of the window ratios after
  2 emittance damping times (t > 9.2 s), per run, emit_x and emit_y. Confirmed if std x sqrt(N)
  agrees across the three N within 2 seed standard deviations.
- Noise check read 2026-11-17 (CC jobs 64163874 to 64163879, with M3 63785461/65/68; 604 windows
  per run): emit_x std x sqrt(N) = 0.94 +- 0.10 (2e4), 0.85 +- 0.17 (5e4), 0.87 +- 0.14 (2e5);
  emit_y 0.64 +- 0.18, 0.71 +- 0.05, 0.65 +- 0.03. Constant across N within the seed spread:
  confirmed, the window scatter is finite-N noise. Largest single run 1.04 / sqrt(N).
- L1 read 2026-11-17 (CC jobs 63785469/71/72): emit_y equilibrium / target 0.9994 +- 0.0044,
  windows within 1.6 % of the model, sigma_delta within 0.4 % of Twiss; emit_x windows 0.9856 to
  1.0133, outside the written range, inside 4 / sqrt(N) = 2.8 %.
- Criterion change after the results, approved 2026-11-17: the emit_x guard is every 0.1 s window
  within 4 / sqrt(N) of the model (replaces 0.997 to 1.009, an observed range of v22.37 runs). Reason:
  the noise check above. emit_y criteria unchanged.
- sigma_delta: the written range 0.997 to 1.009 was not tested by `bench_coupling_compare.py`
  (script bug). Read: M1, M3 inside; L1 seed 2 0.9958. Measurement before any decision (written
  2026-11-17, before reading): on the nine M3 runs (N = 2e4, 5e4, 2e5), sigma_e / Twiss after 2
  emittance damping times cut in 1 s blocks; std of the block means x sqrt(N), and mean ratio per N
  (bias). 20 GeV damps 12 times slower than 45.6 GeV, so the 1 s noise measured there bounds the noise
  of the M1 and L1 flat-top statistic from above.
  First reading: block std 4 % at every N, same mean 1.011: the cut at 2 damping times (9.2 s) is
  inside the sigma_delta transient (injected 6.07 x Twiss, excess decays with 2.3 s, at 1.02 at 15 s).
  Cut moved to t > 25 s (excess below 1e-4), same metric.
  Read (44 blocks per run): std of the 1 s means x sqrt(N) = 0.42 +- 0.10 (2e4), 0.44 +- 0.09 (5e4),
  0.46 +- 0.06 (2e5), constant in N; mean ratio 0.9986, 0.9994, 0.9991 (bias about -0.1 %). Seed
  spread of the flat-top statistic: M1 (2e5) 0.22 / sqrt(N), L1 (2e4) 0.55 / sqrt(N) (3 seeds each).
  L1 seed 2 (0.9958) is 1.4 x 0.46 / sqrt(N) below Twiss.
- Criterion change after the results, approved 2026-11-17: sigma_delta equilibrium mean (M1, M3, L1)
  within 4 x 0.46 / sqrt(N) of Twiss (replaces 0.997 to 1.009). Reason: the measurement above.

### Step 3: IBS kick at minimum Hx, dpx on the map (16); tunes after slicing (22)

- Tunes (22), design to approve before work: after slicing, rematch QX, QY of the sliced line to the
  table with the arc quadrupole families (no tune knob in the V26.1 file; families to be chosen from
  the lattice source), and extend the start check to the sliced line. Benchmark: Twiss of the sliced
  line against the table (tunes, chromaticity, eq_gemitt_x), and the map tunes of a short run read
  from the turn-by-turn centroid against the table.

- Kick point chosen by minimum Hx near the smooth-beta value (approved 2026-11-10); map carries dpx.
- Benchmark: the IBS benchmark again (map and lattice, 20 GeV, N 2.5e10 and 1e11, 20000 particles,
  8000 turns, 3 seeds, with step 2). Pass: lattice/map emit_x growth difference within 2 seed std;
  sigma_delta agreement kept (0.2 % at v22.37).

Design, proposed 2026-11-17 (optics read on cc, image a3159ab22c7b, V26.1 sliced as in the code):
- Tunes (22): the file has the arc family knobs `k1f1`, `k1d1` (1152 quadrupoles each). After slicing,
  match QX, QY of the sliced line to the table (368.225, 283.29) with these two knobs (`line.match`,
  4d Twiss). The start check then runs on the sliced, matched line (tunes, C, alpha_p, eq_gemitt_x,
  chromaticity, tolerance 1e-3 as now). Chromaticity after slicing 2.01 / 2.00 (table 2.0): not matched.
- Kick point (16): the 10 points nearest the smooth beta_x hold no dispersion-free point (current
  choice Hx 3.4e-5 m, 9 % of the ring average 3.6e-4 m). No point has beta_x and beta_y both within
  10 % of the smooth values (39.2 / 50.9 m). xfields scales the IBS kick by sqrt(1 + alpha^2) and the
  emittance at the point, so the IBS kick does not depend on beta or alpha there; it depends on Hx.
  The map optics, the quantum and coupling noise follow the local beta by construction; the wake is
  scaled to the local beta in step 6. Proposed rule: among points with Hx below 1e-3 of the ring
  average (spurious IBS heating below 0.1 % of the rate), the one closest to the smooth beta in both
  planes (smallest max |ln(beta / beta_smooth)|). V26.1: `drift_mb_dis_ss_b.a1.302..3`, s 10321 m,
  beta 64.8 / 31.3 m, alpha -2.64 / 1.22, Hx 1.2e-10 m. The rule of 2026-11-10 read literally (minimum
  Hx near the smooth beta_x) gives `bpm.s1.005`, beta 38.9 / 183.8 m.
- Map: dpx and dpy from the Twiss at the point; the signed `idxmin` on dx goes.
- Benchmark as above, plus the Twiss check of the matched line in every run start.
- Approved 2026-11-18: tune match and kick-point rule B.

Dispersion-independent IBS kick, check before adoption (written 2026-11-18, before code and runs):
- Source: xfields 0.25.8 (pinned) and 0.28.0 (latest, 2026-11-13) apply the IBS kicks to px, py and
  delta at one element; 0.28.0 changes only Twiss field names there. The Nagaitsev rate Tx integrates
  beta (Sx + Sp (D^2 / beta^2 + phi^2) + Sxp) = ... + Sp Hx over the ring: the betatron heating from
  momentum diffusion through dispersion is in Tx. The delta kick at a point with dispersion moves the
  betatron coordinates by -D d(delta), -D' d(delta) and heats again by Hx <d(delta)^2> / 2 per turn.
- Proposed: after the xfields kick, x += Dx d(delta), px += Dpx d(delta), y += Dy d(delta),
  py += Dpy d(delta) (Twiss at the kick), so the delta kick leaves the betatron coordinates unchanged;
  the dispersion heating then enters once, through Tx, at any kick point.
- Test (`bench_ibs_dispersion.py`, one rank, cc): sliced V26.1 at 20 GeV, one-turn map with the optics
  of the kick point, linear longitudinal motion with Qs and beta_s of the 6d Twiss, no radiation; bunch
  N = 1e11, 2e5 particles, Gaussian at the SR equilibrium (eps_y = 0.002 eps_x); 5000 turns; rates
  recomputed every 50 turns. Points: P0 rule B (Hx 1.2e-10 m) and P1 the v22 point (Hx 3.4e-5 m).
  Kick off / on correction, formalisms nagaitsev and kinetic, seeds 1 to 3: 24 runs.
- Pass: (a) with the correction, x - Dx delta and px - Dpx delta are unchanged by the kick to 1e-12 of
  their rms; (b) betatron emit_x growth of P1 corrected and of P0 uncorrected equal to P0 corrected
  within 2 seed std; (c) P1 uncorrected minus P0 corrected equal to the predicted excess
  Hx sum(<d(delta)^2>) / 2 (measured kicks) within 2 seed std; (d) emit_y and sigma_delta growth equal
  in the four cases within 2 seed std. Measured growth against 2 Tx is printed, not judged.
- Spec change before the runs (2026-11-18, smoke test of 20 turns): at the SR equilibrium the Nagaitsev
  amplitude rate is Kx = 3.7e3 /s at N = 1e11 (eps_x 2.3e-11 m, sigma_z 0.74 mm), so without radiation
  the bunch blows up in a few turns and the kinetic kick diverges. The bunch starts at the IBS + SR
  steady state of xtrack (`get_ibs_and_synrad_emittance_evolution`, coupling 0.002), where the rates
  equal the SR damping rates.
  Check (a) restated, same day, before the runs: x - Dx delta is unchanged by the kick, but px - Dpx
  delta also takes the IBS px kick. (a) is: the corrected minus the uncorrected kick, from the same
  random numbers, equals (Dx, Dpx, Dy, Dpy) d(delta) to 1e-12 of the rms of each coordinate.
- Read 2026-11-18 (cc job 64253948, `--read`): FAIL as written.
  Nagaitsev: (a) 4.4e-16; (b) P1 corrected - P0 corrected emit_x growth 1.9e-15 (limit 3.0e-12),
  P0 uncorrected 3.8e-16; (d) emit_y, sigma_delta within limits; (c) excess 1.920e-11 +- 0.038e-11
  against 2.064e-11 predicted, 7 % low, outside 2 seed std. Kinetic: (a) 4.2e-16; (b) P1 corrected
  - P0 corrected -1.45e-11 (limit 3.8e-12); (d) sigma_delta -1.5e-5 (limit 4.2e-6), emit_y outside;
  (c) excess 1.06e-11 against 2.78e-11. Growth / (2 Kx t): 0.80 (nagaitsev), 1.01 (kinetic).
- Diagnostics, written before running (2026-11-18):
  H1, Nagaitsev (c): the prediction is first order; the excess raises emit_x, the rates fall and the
  excess shrinks (P1 uncorrected sigma_delta also 1.3e-6 lower). Test: rates frozen at turn 0
  (`UPDATE_EVERY` > `TURNS`), P0 corrected and P1 uncorrected, 3 seeds. H1 holds if the excess equals
  the prediction within 2 seed std.
  H2, kinetic: xfields friction acts on px - mean(px), which keeps each particle's Dpx delta, so it
  damps the dispersive part where Dpx != 0. Test: kinetic, corrected, at P2 = a point with large Dx
  and Dpx near 0, against P0, 3 seeds. H2 holds if P2 matches P0 within 2 seed std (as P1 does not).
  P2 = `mqd1_half_a.a6.012..exit_map` (Dx 9.3e-2 m, Dpx -2.4e-6, Hx 4.9e-4 m, 14 x P1). Both run with
  the rates frozen at turn 0 (`--diag`), so H2 compares P2 and P0 under the same frozen rates.
- Diagnostics read 2026-11-18 (cc job 64291334): H1 holds: excess 2.332e-11 +- 0.10e-11 against
  2.316e-11 predicted (ratio 1.007); the 7 % of the full test is the rate feedback. H2 fails: kinetic at
  P2, corrected, grows 25 to 29 % less than P0 in emit_x, emit_y and sigma_delta. Cause found in the
  source and checked: `IBSKineticKick.compute_kinetic_coefficients` divides the ring integrands by
  `circumference * sigma_x * sigma_y`, the rms sizes of the bunch at the kick point (0.25.8 and 0.28.0),
  where the Nagaitsev rates use sigma_x(s) sigma_y(s). Coefficients computed directly for bunches
  matched at P0, P1, P2 (2e5 particles): all six scale as (sigma_x sigma_y)_P0 / (sigma_x sigma_y)
  to 4e-4 (P1 0.9353 against 0.9353, P2 0.7525 against 0.7524).
- Conclusion: the betatron-preserving delta kick removes the kick-point dependence of the Nagaitsev
  kick (checks a, b, d; c explained by H1). The kinetic kick has a second, upstream dependence on the
  kick point; no stored run used it (the formalism is not exposed, default nagaitsev); the code
  refuses it until xfields is fixed.
- Implemented 2026-11-18: 44a683b4 (tune match, kick point, map dpx/dpy), f57934a (betatron-preserving
  delta kick), 7fdedf2 (kinetic refused). Smoke runs cc 64308547 (map), 64308548 (lattice), IBS on: tunes
  368.21798 / 283.28768 matched to the table within 1.5e-6, start check largest 2.2e-4, kick point
  `drift_mb_dis_ss_b.a7.302..3` (beta 64.81 / 31.31 m, Hx 6.3e-12 m). The table has no chromaticity:
  the start check cannot compare it (2.01 / 2.00 after slicing).

Benchmark, proposed 2026-11-18, before any run (to approve):
- Runs: `NAME=v23_ibsb MAP_TURNS=8000 submit_ibs_bench.sh map` and `... lattice`: 20 GeV, matched
  bunch, SR and IBS (Nagaitsev), N = 2.5e10 and 1e11, SR-only reference, seeds 1 to 3, 20000
  macroparticles, 8000 turns both origins; map 4 x 2 cores, lattice 4 x 28 (cost from the v22
  scaling jobs: up to 13 h, 24 h limit, resume). 18 jobs.
- Metric: emit_x and sigma_delta of each IBS run over the SR-only run of the same origin and seed,
  mean over turns 7800 to 8000; per N, lattice minus map.
- Pass: lattice minus map within 2 pooled seed std, emit_x and sigma_delta, both N. The "0.2 % kept" on
  sigma_delta is replaced by the seed criterion: finite-N noise of sigma_delta at 2e4 particles is
  0.3 % (step 2). Reference values v22.37: emit_x ratio lattice 1.138 / map 1.119 (2.5e10), 1.440 /
  1.385 (1e11).
- The tune check by tracking is dropped: the map takes the tunes of the Twiss of the matched line, and
  the lattice tracks that line; the start check prints them.
- Benchmark approved 2026-11-18; submitted on cc at cbe58f0: map 64308810 to 64308818, lattice
  64308819 to 64308827.
- Read 2026-11-19 (`bench_ibs_compare.py`, 18 jobs completed, commit cbe58f0, 20000 macroparticles,
  8000 turns): PASS. Ratio IBS / SR-only, mean over turns 7800 to 8000, seed mean +- std:
  N 2.5e10: emit_x lattice 1.1206 +- 0.0040, map 1.1150 +- 0.0025, difference +0.0056 (limit 0.0067);
  sigma_delta 1.1065 +- 0.0026, 1.1082 +- 0.0020, -0.0017 (limit 0.0047).
  N 1e11: emit_x 1.3707 +- 0.0047, 1.3718 +- 0.0093, -0.0011 (limit 0.0148); sigma_delta
  1.3060 +- 0.0016, 1.3086 +- 0.0037, -0.0026 (limit 0.0057).
  Against v22.37 (lattice / map emit_x 1.138 / 1.119, 1.440 / 1.385): the lattice drops 1.138 to
  1.121 and 1.440 to 1.371, the map 1.119 to 1.115 and 1.385 to 1.372; lattice minus map goes from
  +0.019 / +0.055 to +0.006 / -0.001. SR-only baselines, not judged: emit_x map 3.163e-10, lattice
  3.135e-10 m (+- 1.6e-12); sigma_delta 6.193e-4, 6.225e-4 (+- 2e-6).
- Decided 2026-11-18: the correction is adopted (step 3). Not fixed upstream (0.28.0, main 5f141fb,
  release/0.28.1): reported as xsuite/xfields issues 232 (kinetic coefficients), 233 (dispersion
  double count), 234 (unseeded rng).
- Upstream 2026-11-19: all three fixed in xfields 0.28.2 (PRs 235, 236, 237). Pins unchanged (0.25.8);
  a pin bump to 0.28 is a separate decision (API changes in 0.28.0, results to re-check).

### Step 4: wake and damper across ranks (9)

- Slice moments summed over ranks before the wake kick (one bunch, all ranks); damper on the global
  centroid. Implementation from the xfields/xwakes source of the pins.
- Benchmark: map, wake on, N 1e11, 200000 particles, 2000 turns, 3 seeds, 1 and 4 ranks. Pass: mean_z,
  sigma_z, centroid spectra agree within seed spread. Damper: damping time against the gain set.

Source, read 2026-11-19 in the image (xfields 0.25.8, xwakes 0.2.6): the slicer sums weight, weight x
coordinate and weight x second moment per slice, and the wake convolution reads `num_particles` and the
slice means; nothing reads a communicator outside the multi-bunch pipeline. The damper takes the plain
mean of px, py of its own particles (`np.mean(particles_moment[slot_mask])`, which overwrites the slice
mean on the line before). The IBS kicks already take the intensity of the whole bunch (`ibs_kicks.py`),
and space charge takes N from the table: neither is affected.
- Implemented 2026-11-19: f63bdf96. After every slicing of the wake, the slice sums are summed over the
  ranks (`wake_ranks.sum_slices_over_ranks`); `wake_ranks.BunchDamper` kicks with the centroid of the
  whole bunch. The ignored `communicator` settings are gone. Check (`test_wake_ranks.py`, laptop, image
  pins in `venv/`): resonator wake and damper, 20000 particles, 5 turns; kicks on 4 ranks equal the
  1-rank kicks to 1.0e-15 of the rms kick (plain xwakes: 2.5); on 1 rank bit-identical to xwakes. Smoke
  run of `run_simulation.py`, 2 ranks, wake and damper on, 50 turns: completed.
- Damper gain: `damping_time = 1/310` is passed as the xwakes gain g (per turn). With px -> (1 - g) px
  on a linear one-turn map the centroid amplitude falls by sqrt(1 - g) per turn: amplitude damping time
  -2 / ln(1 - g) = 618.0 turns, emittance damping time 309 turns. Open: is 310 turns meant as the
  amplitude or the emittance damping time? The benchmark tests the 618.0 turns of the code as it is.

Benchmark, proposed 2026-11-19, before any run (to approve):
- A, wake (cc, `submit_tmci.sh`): map, matched bunch, wake on, IBS off, damper off, CHROMA=1, N 1e11,
  200000 macroparticles, 2000 turns, MOMENTS=0, COMPUTE_TUNES=0, seeds 1 to 3, 1 rank x 16 cores and
  4 ranks x 4 cores, 32 GB, 1 h (v22.35 jobs 63092520, 63092521: 6 and 4 min). 6 jobs.
  Metric: per run, mean_z and sigma_z averaged over turns 1500 to 1999; tune of the largest peak of
  mean_x and of mean_y (NAFF, turns 0 to 1999). Pass: per observable, 4 ranks minus 1 rank (seed means)
  within 2 pooled seed std. Before the fix (v22.35, seed 1): mean_z -7.22 / -2.18 mm, sigma_z 4.86 /
  3.55 mm (1 / 4 ranks).
- B, damper (laptop, `run_simulation.py` in `venv/`, cpu kernel): map, wake off, IBS off, chromaticity
  0, detuning 0, transverse jitter 1 sigma in x and y, 20000 macroparticles, 2000 turns, seed 1; damper
  on at 1 and 4 ranks, damper off at 1 rank (radiation damping reference). 3 runs.
  Metric: fit of mean_x and mean_y to A exp(-n / tau) cos(2 pi Q n + phi), turns 0 to 1999; damper
  rate 1 / tau(on) - 1 / tau(off). Pass: damper damping time within 2 fit std of 618.0 turns, 1 and 4
  ranks, both planes, and 1 and 4 ranks within 2 fit std of each other.
- Benchmark approved 2026-11-19. A submitted on cc at 2130ff9: jobs 64314132 to 64314134 (1 rank, seeds
  1 to 3), 64314135 to 64314137 (4 ranks). The damper gain was set after coupled-bunch studies (user,
  2026-11-19); the CBI notebooks give growth times as 1 / (T0 alpha), amplitude convention, as the table
  SR damping time (30489 turns): the 310 turns read as an amplitude damping time. The code gives 619.
- Correction before reading: -2 / ln(1 - 1/310) = 619.00 turns (618.0 above is an arithmetic slip; the
  reader computes it from `DAMPER_GAIN`).
- B read 2026-11-19 (laptop, `bench_wake_ranks.py damper`, code 2130ff9 + DAMPER_GAIN constant, same
  value): FAIL as written. Damper damping time x 618.92 (1 rank), 619.01 (4 ranks); y 619.04, 618.99;
  all within 0.015 % of 619.00; radiation only 30497 / 30462 turns (table 30489). Fit std about 0.005
  turns; 1 and 4 ranks differ by 0.09 (x) and 0.05 (y) turns.
- Diagnostic, written before running: H1, the fit std holds the residual of one noise realisation only,
  and the runs differ in their quantum noise (seeded per rank). Test: damper on, 1 rank, seeds 2 and 3,
  otherwise as B. H1 holds if the seed-to-seed spread of tau is of the order of the 1 / 4 rank
  difference (0.05 to 0.09 turns).
- Diagnostic read 2026-11-19: H1 holds. Damper on, 1 rank, seeds 1, 2, 3: tau x 618.92, 619.09, 619.07
  (mean 619.03 +- 0.09), y 619.04, 618.99, 618.98 (619.00 +- 0.03); the 4-rank values 619.01 / 618.99
  lie in the seed range. The fit std is not the run-to-run scatter. Open for the user: B read with the
  seed spread in place of the fit std (a criterion change after the results).
- Decided 2026-11-19 (user): B judged on the seed scatter; damper gain for a 310-turn amplitude damping
  time. Old gain read on the seed scatter: 4-rank values within 2 seed std of the 1-rank seed means
  (x 619.01 against 619.03 +- 0.09, y 618.99 against 619.00 +- 0.03), and the means within 2 std /
  sqrt(3) of 619.00. Gain 1 - exp(-2 / 310) = 6.43e-3 (aa85ff4a; summaries flag older damper runs).
- B again at the new gain, written before running: as B, damper on, seeds 1 to 3 on 1 and on 4 ranks,
  damper off on 1 rank seed 1; 7 runs. Pass, per plane: 4 ranks minus 1 rank (seed means) within 2
  pooled seed std, and the mean of the 6 runs within 2 pooled std / sqrt(6) of 310.00 turns
  (`bench_wake_ranks.py damper`).
- B at the new gain read 2026-11-19 (laptop, code d160847): PASS. Damper tau x 1 rank 309.992 +- 0.025,
  4 ranks 309.982 +- 0.069 turns (4 - 1 -0.010, limit 0.103; mean - 310 -0.013, limit 0.042); y 310.000
  +- 0.004, 309.992 +- 0.013 (-0.008, limit 0.019; -0.004, limit 0.008). Radiation only 30497 / 30462
  turns (table 30489). Three of the seven runs returned exit 1 from the laptop OpenMPI teardown after
  writing all 2000 turns (cc runs end with 0).
- A read 2026-11-19 (cc jobs 64314132 to 64314137, `bench_wake_ranks.py wake`): mean_z 1 rank -6.805 +-
  0.45 mm, 4 ranks -6.823 +- 0.49 mm (4 - 1 -0.018, limit 0.93); sigma_z 5.059 +- 0.20, 5.158 +- 0.26 mm
  (+0.099, limit 0.47): pass. Tunes not evaluable: NAFF returns nan on 2 of 6 runs (float64 too), and
  NAFF and an FFT peak differ by up to 0.08 where both exist. The horizontal centroid has no stationary
  line: sigma_x grows 15 to 18 times in 2000 turns and mean_x reaches 0.5 to 2 sigma_x(0) in the first
  100 turns, then decays, on 1 and 4 ranks alike; mean_y stays at 0.002 sigma_y. Open for the user: the
  tune criterion. Finding for steps 5 and 6: horizontal blow-up at N 1e11 with wake; hypotheses (a)
  single-bunch instability, (b) KNOWN_ISSUES 12 (wake from <beta> applied at beta_x 64.8 m), (c) 11.
- Decided 2026-11-19 (user), criterion change after the results: the tunes are replaced by the centroid
  spectra, as the step was first written. Seed-averaged |FFT| of mean_x and mean_y (Hann), windows turns
  0 to 499, 500 to 1499, 1500 to 1999; per bin, 4 ranks minus 1 rank within 2 pooled seed std; pass if at
  most 5 % of the bins fall outside (2 std leaves about 5 % outside by chance). Mode follow-up by FFT
  with intensity varied, and the horizontal blow-up, go to steps 5, 6 and 10.
- Spectra read 2026-11-19: FAIL as written. Bins outside: mean_x 4.0, 6.6, 4.4 %; mean_y 2.0, 3.4, 4.4 %
  (windows 0-499, 500-1499, 1500-1999). The "about 5 % by chance" above was not derived: with 3 seeds and
  Rayleigh-like amplitudes the chance fraction is unknown.
- Diagnostic (permutation, same data): the 10 splits of the 6 runs into 3 + 3 give 2.0 to 21.9 % of bins
  outside, median about 5 %. The rank split ranks 4, 8, 3 of 10 (mean_x) and 1, 1, 2 to 4 (mean_y): never
  the extreme split. The large fractions come from splits that separate seeds: the same seed gives nearly
  the same early centroid on 1 and 4 ranks (rms turns 0-100: 2.07 / 2.06, 0.54 / 0.52, 1.61 / 1.69 of
  sigma_x(0)). Open for the user: judge the spectra by the permutation rank (the rank split not the most
  extreme of the 10).
- Spectra, paired design, approved 2026-11-19 before the runs (replaces the bin count and the 3 + 3
  permutation). Same seed gives a bit-identical turn-0 bunch on 1 and 4 ranks (checked, seeds 1 to 3);
  the runs part through the per-rank noise streams.
  Runs (cc, clone kept at 2130ff9): as A, seeds 4 to 10 on 1 and 4 ranks (14 jobs); control: 1 rank,
  N 0.9e11, seeds 1 to 10 (10 jobs). Ten pairs per comparison.
  Spectra: FFT of mean_x and mean_y (Hann, mean removed) in the windows 0-499, 500-1499, 1500-1999, each
  divided by the square root of its total power (amplitude out, frequency content and phase kept).
  Test 1, frequency content: per pair the difference of the normalised power spectra. Test 2, phase and
  frequency: per pair the difference of the normalised complex spectra. Statistic: sum over bins of
  |mean over pairs|^2 / (variance over pairs / n). p by the 1024 sign flips of the pair differences
  (exchangeable when the rank count has no effect).
  Pass: p >= 0.025 for each test, 4 ranks against 1 rank. Control: both tests on N 0.9e11 against 1e11
  (1 rank); a p >= 0.025 there means the tests do not resolve a 10 % change in N, and the rank pass
  carries that limit.
- Spectra read 2026-11-19 (cc jobs 64350530 to 64350554 without 64350537, all exit 0; reader a051cb9;
  seeds 1 to 3 from 64314132 to 64314137): PASS. 4 ranks against 1 rank, 10 pairs: p power 0.506,
  p complex 0.137. Control, N 0.9e11 against 1e11, 10 pairs: p power 0.006 (resolved), p complex 0.453
  (not resolved). The smallest p reachable is 2 / 1024. The power test resolves a 10 % change in N and
  finds no rank effect. The complex test does not resolve that change, so its rank pass carries no
  sensitivity to a change of that size. Step 4 A and B pass.

### Step 5: wake sign (11)

- Sign convention of the table checked against the upstream model (IW2D/CST, K.H. Kim) and the xwakes
  convention; one conversion function, tested.
- Benchmark: energy loss per pass against k_loss from Re Z for the bunch; synchronous zeta shift sign and
  size; potential-well lengthening against a Haissinski solution of the same wake, 1 rank and 4 ranks.
- Convention check 2026-11-19 (laptop): kick factors of a 4 mm Gaussian from the wake (double integral,
  xwakes time axis t = -zeta / (beta c)) and from the impedance ((1 / pi) int Re Z or Im Z exp(-(w
  sigma / c)^2) dw). xwakes resonator (Q 1, 3 GHz): wake / impedance +1.004 longitudinal, +1.000
  dipolar. HEB table against `wake_components/Z_total_*.txt`: longitudinal -1.031, dipolar x +1.022,
  y +0.968. Longitudinal loss factors at 4 mm, xwakes convention, all negative: resistive wall
  (IW2D) -2.1e14, bellows -1.4e13, RF -2.5e12, BPM -3.6e9 V/C; every table of `_inputs/` and the
  PyHEADTAIL tables of `input_data/` too. A resistive wall cannot feed the bunch: the tables count a
  loss as negative. The time axis is right (tail to s = +200 mm, dipolar signs agree).
- Source and manual check 2026-11-20 (user: read the xsuite source, comments and references). Xsuite
  physics manual ch. 16: Eq. 16.3.1 d delta = -q^2 e^2 / (m0 gamma beta0^2 c^2) int lambda W_s, "a
  positive wake causes the particles to lose energy" (also `convolution.py`, `scaling_constant *= -1`);
  Z_s = int exp(-j w t) W_s dt (Eq. 16.4.2, Mounet thesis Eq. 1.216); time axis z = -beta0 c t (Eq.
  16.1.3, `function_vs_zeta`). Classic thick wall (Eq. 16.6.5, Chao ch. 2) W_s = -L / (4 pi r)
  sqrt(Z0 rho / (pi c)) t^-3/2, with the note that IW2D wakes are positive near 0 and follow this
  formula after a few oscillations. The IW2D resistive-wall table: tail fitted to A s^-3/2 over s 5 to
  150 mm (residual 5 %), A = -0.96 times the xwakes formula for Cu, 30 mm, L = C; the dipolar tail
  (A s^-1/2) +0.73 times its formula (elliptic chamber and coating not in the formula). Same verdict as
  the impedance check, by a time-domain route.
- Fix (7bf0dad6): `_classes/wake_table.py`, `read_wake_table`, the one reader of the tables: SI units,
  longitudinal negated, dipolar unchanged. Same values as the old path up to the sign (2e-16, all 7
  tables). One pass, 4 mm, 1e11, 400000 particles: loss 8.277 MeV, e N k_Z 8.013 MeV (ratio 1.033).
  Summaries flag wake runs before 7bf0dad6 (WAKE_SIGN_FIX, VERSION 9).
- Benchmark, written before running (awaiting approval):
  - A, energy loss per pass (laptop, `bench_wake_sign.py loss`, `mpirun -n 1` and `-n 4`): Gaussian
    bunch, N 1e11, sigma_z 2, 4, 6 mm, 400000 particles, one pass through the wake element built from
    `read_wake_table` (500 slices over +-6 sigma), slices summed over ranks. U = -<d delta> p0c beta0.
    References: k_W (double integral of the table) and k_Z (Re Z). Numerical error e_n: |U(1000
    slices) - U(500)| plus the spread of U over seeds 1 to 3. Pass per sigma: U > 0; |U / (e N k_W) - 1|
    <= e_n / U; |U / (e N k_Z) - 1| <= |k_W / k_Z - 1| + e_n / U (the upstream W / Z mismatch, measured
    from the input files alone); 4 ranks equal 1 rank to 1e-12 of U.
  - B, potential well (`bench_wake_sign.py haissinski`, cc): map RF as in production (Vtot, freq,
    alpha, C, gamma from the run inputs; lag compensating U0), SR, noise and transverse wake off,
    longitudinal wake from `read_wake_table`. Haissinski solution of that RF and wake for sigma_delta
    1e-3 (the injected spread; 3.94 mm at N = 0), solved on a z grid; the bunch (200000 particles) is
    sampled from it: z from rho(z), delta Gaussian. Any function of H is stationary, so the bunch must
    stay. N 0 (control of the RF convention), 2.5e10, 5e10, 1e11; seeds 1 to 3; 2000 turns (68
    synchrotron periods); 1 rank, and 4 ranks at 1e11. Metric: mean_z and sigma_z over turns 500 to
    1999 minus the Haissinski values. Pass per N: within 2 seed std plus the grid error of the
    solution (step halved). Precondition stated now: if sigma_delta grows by more than 2 seed std, that
    N is above the microwave threshold, the comparison does not apply there and is reported as such.
    Control of resolution: the same initial bunch tracked with the old sign at 1e11 must leave the
    limit.
  - C, production path (cc, `submit_tmci.sh`, as step 4 A: map, matched, wake on, SR on, CHROMA=1,
    N 1e11, 200000 particles, 2000 turns, 4 ranks, seeds 1 to 3): mean_z over turns 1500 to 1999 of
    the sign of a loss (positive in xsuite; audit: -6.08 mm before, +6.05 mm with the sign flipped).
    Sign only; also records sigma_x for the horizontal blow-up finding (steps 6, 10).
- A read 2026-11-20 (laptop, `bench_wake_sign.py loss`, code at ad162e8 plus the bench): pass at all sigma, 1 and
  4 ranks. U = 16.444 / 8.277 / 5.898 MeV at 2 / 4 / 6 mm; U / (e N k_W) - 1 = +3.8e-3, +2.8e-3, +2.5e-3 (e_n / U
  4.7e-3, 3.4e-3, 3.3e-3); U / (e N k_Z) - 1 = +2.5e-2, +3.4e-2, +3.6e-2 (limit |k_W / k_Z - 1| + e_n / U = 2.6e-2,
  3.4e-2, 3.7e-2). 4 ranks equal 1 rank to 1 ulp (1.5e-16).
- B, change of design before the benchmark runs (2026-11-20), from exploratory runs (seed 1, 300 to 600 turns,
  labelled here, not benchmark results):
  - Unit bug found and fixed in the solver (wake energy missing the factor e).
  - With one map and one wake kick per turn (as written), the bunch starts a dipole oscillation (0.3 mm at 2.5e10,
    centroid delta -8e-5 at the monitor) and its centre sits eta L <F_w> / 4 = -0.024 mm from the Haissinski mean;
    at N = 0 sigma_z is 0.51 % low (derived for the half-drift, kick, half-drift map: cos(pi Qs), -0.56 %). The
    decoherence of that dipole made sigma_delta grow at 1e11 (+3 % in 400 turns), which looked like a microwave
    instability and is not one: with substeps it stays flat.
  - Change: the turn is split into K = 10 map segments, each followed by the wake scaled by 1 / K; the bias goes as
    1 / K^2. Exploratory, seed 1: N 0 mean +0.0028 mm (Haissinski +0.0027), 2.5e10 +1.8412 (+1.8379), 1e11 +6.512
    (+6.505); K = 20 changes the means by 0.3 um or less; sigma_z -0.1 to -0.2 %, the sampled sigma_delta of seed
    1 (-0.19 %), covered by the seed scatter. Old sign at 1e11: the bunch leaves to -7.1 mm, sigma_delta +18 %.
  - Revised pass, per N: |mean - Haissinski| <= 2 seed std + grid error + e_K, e_K = |K 20 - K 10| of seed 1, for
    mean_z and sigma_z. Runs (`submit_wake_sign_bench.sh haissinski`, one run per job, `wake_sign_job.sh`): N 0,
    2.5e10, 5e10, 1e11 x seeds 1 to 3 at K 10, seed 1 at K 20; 1e11 on 4 ranks, seeds 1 to 3; old sign at 1e11,
    seeds 1 to 3 (must be resolved). 22 jobs. Approved 2026-11-20 (user). Submitted on cc at 820e56a: B jobs
    64476831 to 64476852 (INPUTS: run 64314132), C jobs 64469146 to 64469148. The 4-rank jobs 64476847,
    64476849, 64476851 failed at launch (too few MPI slots: 4 tasks x 1 CPU on hardware threads; fixed in
    4ac3606) and were resubmitted as 64476883 to 64476885 at 4ac3606.
- C read 2026-11-20 (jobs 64469146 to 64469148, exit 0, 12 to 16 min; reduced on cc to the bunch series):
  pass. mean_z over turns 1500 to 1999: +6.482, +6.467, +6.487 mm (seeds 1 to 3; step 4 A before the fix
  -6.8 mm). sigma_z 5.00 to 5.01 mm. Horizontal blow-up unchanged: sigma_x x15.5, x14.4, x14.3 in 2000 turns;
  hypothesis (c) of the step 4 finding (longitudinal wake sign, issue 11) is excluded as its cause; (a) and (b)
  remain, for step 6.
- B read 2026-11-20 (22 jobs above, exit 0, 6 to 36 min; `bench_wake_sign.py read`, INPUTS run 64314132): pass at
  every N, 1 and 4 ranks. mean_z minus Haissinski [mm] (limit): N 0 -0.0003 (0.0003), 2.5e10 +0.0000 (0.0053),
  5e10 +0.0002 (0.0082), 1e11 -0.0003 (0.0114); sigma_z -0.0010 (0.0115), -0.0011 (0.0103), -0.0009 (0.0092),
  -0.0000 (0.0073). Haissinski mean_z +0.0027, +1.8379, +3.5065, +6.5053 mm. sigma_delta growth below 2.2e-4,
  within its seed std (7e-4): no N above the microwave threshold. 4 ranks equal 1 rank at the printed digits.
  Old sign at 1e11: mean_z -6.20 +- 0.70 mm (diff -12.7, limit 1.39), sigma_delta +37 +- 19 %: resolved.
  Reader bug found at this read and fixed before the verdict: e_K was taken as |K 20 (new sign) - K 10 (group
  seed 1)|, which for the old-sign group is the 12.7 mm sign difference and gave a limit of 13.7 mm (NOT resolved).
  Now e_K comes from the new-sign 1-rank pair at the same N, as defined above; the new-sign groups are unchanged.
- Step 5 passed (A, B, C). Reader fix and verdict approved 2026-11-20 (user); tag v23.5, journal R-0015.

### Step 6: wake beta normalisation (12)

- Normalisation <beta> of the upstream model checked at source; kick scaled to the local beta of each
  origin.
- Benchmark: mode-0 tune shift slope dQ/dN, map and lattice, against the analytic value from the
  effective impedance with the same beta. Pass: map, lattice and analytic within the fit uncertainty.
- Source check 2026-11-20 (upstream ImpedanCEI/fcc_ee_booster_pywit_model, main, and K.H. Kim's fork; talk
  K.H. Kim, HEB impedance status, 2026-10-28, indico.cern.ch/event/1751108/contributions/7363965):
  - The wake model of `heb_wake_total.csv` was built on our lattice: its `data/optics/v26_1/heb_ring_z.json` has the
    sha256 of `_inputs/heb_ring_z_v261.json`.
  - <beta> is the length-weighted mean of beta over the resistive-wall pipe elements, from a twiss of that lattice
    (`fcc_ee_booster_pywit_model.py`, `beta_x_avg`). The example notebook of the same commit (8d4b40e, 2026-05-10)
    prints 58.218 / 68.092 m and the RF weight 269.15 = 112 x 139.906 / 58.218.
  - The dipole columns of `heb_wake_total.csv` equal 0.98345 x RW + RF + BPM + bellows of the beta-weighted
    component files of that commit (coefficients from a least-squares fit, residual 4e-4). So the table carries
    <beta> = 58.218 / 68.092 m. The longitudinal column equals `W_total_long` to 2e-14. The RW factor 0.98345 is
    (C - 1500 m of bellows) / C, while the RW file header says the bellows length is already subtracted: a possible
    double subtraction of 1.7 % of the RW dipole, to ask the author.
  - The `wake_scaled/` tables are built by `rf_scaling.py` from the same beta-weighted components: same <beta>.
  - V26.2 (2026-10-26, other lattice, Q 370.225 / 278.290, dipoles in V/pC/mm) has <beta> 58.582 / 68.973 m
    (RF, BPM and wiggler weights all give it). Not used in v23.
- Fix: in `_set_wake` the dipole columns are multiplied by <beta> / beta at the wake element, per plane (thin
  kick: the coherent tune shift goes as beta times the kick, so a kick at beta_local carries <beta> / beta_local
  of the table). beta_local: the kick point on the map (39.07 / 59.30 m; factors 1.490 / 1.148), the twiss at the
  wake element on the lattice (77.04 / 71.25 m; 0.756 / 0.956). <beta> is held in `wake_table.py`, keyed by the
  sha256 of each table it is valid for (heb_wake_total, the five wake_scaled tables), with the source above. A
  table without an entry (legacy/, any new file) stops the run when the transverse wake is on.
- Benchmark (written before any run):
  - Question: does the tracked dipolar wake give the same coherent effect on the map and the lattice, equal to the
    table at <beta>?
  - Metric: effective normalisation beta_eff = -4 pi p0c beta0 (dQ/dN) / (e kappa), per plane, where dQ/dN is the
    slope of the centroid tune against N and kappa the dipolar kick factor of the table for the measured sigma_z
    (Gaussian, the 0.4 mm source deconvolved). xfields kick: dpx = e N kappa x_mean / (p0c beta0), positive
    (`convolution.py`, no sign flip for transverse), so dQ = -beta_local e N kappa / (4 pi p0c beta0) for a thin
    kick. Expected: beta_eff = <beta> after the fix; beta_local before.
  - Runs: map and lattice, wake on (all columns), SR on, IBS off, damper off, CHROMA=0, matched bunch, 50000
    particles, 1024 turns, initial offset 0.1 sigma in x and y; N 0, 2.5e9, 5e9, 1e10 (dQ up to 4e-3, about
    0.12 Qs: first-order regime); seeds 1 to 3. Tune by NAFF of mean_x, mean_y over turns 0 to 1023; slope by
    linear fit per seed. Control: the same at 1e10 and 0 with the unscaled wake (code before the fix).
  - Pass, per plane: |beta_eff(lattice) - beta_eff(map)| <= 2 combined seed std. Control resolved: before the fix
    the two differ by the ratio of local betas (1.97 / 1.20).
  - Reported, not deciding: beta_eff against <beta>. The thin-kick, rigid-bunch formula for mode 0 is first order;
    radial-mode mixing at finite Qs is not bounded here, so the difference is an observation. It cancels in the
    map-lattice comparison.
  - Also recorded: sigma_x at N 1e11 on the map after the fix (step 4 finding; the map kick in x rises by 1.49).
- Design corrections before any run (2026-11-21), found while implementing:
  - Map kick point: since step 3 it is drift_mb_dis_ss_b.a7.302..3 at beta 64.81 / 31.31 m (the 39.07 / 59.30 m
    above and in KNOWN_ISSUES 12 date from before step 3). Map factors <beta> / beta_local are 0.898 / 2.175, lattice
    0.756 / 0.956 (wake at the end of the line, beta 77.06 / 71.25 m). Before the fix, lattice / map beta_eff is
    1.189 / 2.276. After the fix the map kick goes down by 10 % in x and up by a factor 2.17 in y.
  - Chromaticity: CHROMA=0 zeroes dQ' on the map only; the lattice keeps its own +2.00 / +2.00. The runs use CHROMA=1
    (dQ' = 2 on both, as in production). Head-tail phase at 4 mm about 0.06; it is the same on both origins.
  - N 0 is a run without wake (the tune at N 0 does not depend on the wake code), shared by the fixed and control
    fits. Control: 1e10 only, run from a checkout at dd1feeb (v23.5 plus the offset in submit_tmci.sh).
  - Fit: beta_eff = -dQ/dX, X = e N kappa(sigma_z of the run) / (4 pi p0c beta0), so the bunch lengthening with N
    enters kappa run by run.
  - Jobs (`submit_wake_beta_bench.sh`): fixed 24 (12 map, 1 x 4 CPUs, 30 min; 12 lattice, 4 x 28 CPUs, 3 h 30 from
    2.85 s/turn at 20000 particles in step 3, scaled to 50000), control 6, blowup 3 (map, 1e11, 2000 turns).
  - Corrections approved by the user 2026-11-21.
  - Submitted on cc 2026-11-21 (`code/logs/v23_step6_submit.txt` there): fixed 64591475 to 64591498 from
    2158f31, control 64591499 to 64591504 from the worktree xsuite_heb.v23_ctl at dd1feeb, blowup 64591505 to
    64591507.
  - 64591485 and 64591487 (map, seed 2, 2.5e9 and 5e9) stopped at turn 128 by the timeout guard (88 s per
    chunk on their nodes, 30 min limit). Rerun fresh with the same parameters and 1 h: 64593121, 64593122.
- Result (2026-11-21, `bench_wake_beta.py` at db61527, 3 seeds): FAIL.
  - fixed x: beta_eff map 59.610 +- 0.022, lattice 57.687 +- 0.258 m, lattice - map -1.922 (limit 0.299).
  - fixed y: beta_eff map 72.721 +- 0.335, lattice 71.771 +- 0.412 m, lattice - map -0.950 (limit 0.613).
  - control x: map 66.868 +- 0.033, lattice 77.255 +- 0.330 m, lattice - map +10.387 (limit 0.383).
  - control y: map 38.140 +- 0.223, lattice 76.266 +- 0.935 m, lattice - map +38.125 (limit 1.110). Resolved.
  - <beta> 58.218 / 68.092 m (reported only).
  - Observation, not part of the verdict: -dQ/X per run falls with N on both origins (map x 68.0, 61.5, 60.2;
    y 92.1, 80.4, 73.9 at 2.5e9, 5e9, 1e10), so dQ is not proportional to X through the wake-off run.
  - Blowup, map 1e11 after the fix, 2000 turns: sigma_x 182 um to 2416 / 2465 / 2590 um (seeds 1, 2, 3);
    sigma_y 40 um to 38.6 / 47.6 / 37.7 um.
- Follow-up to the FAIL (2026-11-21), design for approval. Question: why -dQ/X falls with N.
  - Facts so far (exploratory, scratchpad `step6/instrument.py`, all 3 seeds):
    - The wake flag adds the wake element only (`_set_wake`); every term in it scales with N. No code path gives
      a tune offset independent of N.
    - The wake-off centroid tune drifts within the run: last minus first 256-turn window +1.4 to +1.5e-4 (map x),
      +2.1 to +3.0e-4 (map y), +2.4 to +2.6e-4 (lattice y), lattice x -0.02 to -2.6e-4; centroid amplitude halves.
      At 1e10 with wake the windows agree to about 1e-5 (x) and 1e-4 (y).
    - Slopes from wake-on points only (no wake-off run): map x 54.9 (2.5e9 to 5e9) and 58.9 m (5e9 to 1e10),
      lattice x 52.6 and 58.1 m, seed std about 0.1 (map) and 0.7 (lattice). The slope rises with N while
      -dQ/X falls, so the wake-on points extrapolate to X = 0 at about 2e-4 from the wake-off tune.
    - NAFF and a damped-sinusoid fit differ by 2 to 7e-5 at 2.5e9, by 1e-5 or less at 1e10.
  - Hypotheses:
    - H-ref: the wake-off reference is not the zero-intensity limit of the coherent tune: without wake the centroid
      decoheres (chromaticity with synchrotron motion, amplitude detuning) and its tune drifts.
    - H-lin: dQ is not linear in N (mode 0 pushed by mode -1 as dQ approaches Qs = 0.034).
    - H-code: an N-independent term from the wake flag. Contradicted by the code reading.
  - E1 (tests H-ref, chromatic part): map, CHROMA=0, WAKE=0 at 1e10 and WAKE=1 at 2.5e9, 5e9, 1e10, 3 seeds,
    otherwise as the fixed set. H-ref (chromatic) supported if the wake-off window drift is below 2e-5 in both
    planes and -dQ/X at the three N agree within 2 seed std. A remaining drift with the same size points to
    the amplitude detuning; a flat drift with -dQ/X still falling contradicts H-ref.
  - E2 (shape near N = 0): map, CHROMA=1, WAKE=1 at 1e8, 5e8, 1e9, 3 seeds. Q0 seed scatter is about 1e-5 and
    dQ(1e8) about 4e-5 (x), 3.5e-5 (y). H-ref predicts dQ(1e8) near the wake-off tune drift scale (offset
    present at the smallest N, about 2e-4); a continuous approach to the wake-off tune (dQ(1e8) within 2 seed
    std of slope(2.5e9 to 5e9) x X) contradicts an offset and puts the change of slope in N (H-lin).
  - H-lin is read from E1 and E2 together: slope change between 2.5e9 to 5e9 and 5e9 to 1e10 at CHROMA=0 and 1.
  - Jobs: 21 map jobs, 1 x 4 CPUs, 1 h (12 to 15 min measured, 88 s per chunk on slow nodes).
  - E1 and E2 approved by the user 2026-11-21 (`submit_wake_beta_bench.sh e1`, `e2`).
  - Submitted on cc 2026-11-21 from 684ff36 (`code/logs/v23_step6_followup_submit.txt` there): E1 64597363 to
    64597374, E2 64597375 to 64597383.
  - Result (2026-11-22, scratchpad `step6/followup.py`, NAFF as `bench_wake_beta.read`, 3 seeds):
    - E1 (CHROMA=0): wake-off drift x +13.8 to +15.3e-5, y +21.3 to +29.6e-5 (criterion below 2e-5: not met,
      same size as at CHROMA=1). -dQ/X x 67.18 +- 0.31, 61.14 +- 0.12, 59.84 +- 0.04 m; y 90.58 +- 0.75,
      79.59 +- 0.60, 73.27 +- 0.34 m at 2.5e9, 5e9, 1e10 (not flat; all pairs outside 2 seed std). H-ref through
      chromaticity contradicted; per the design the remaining drift points to the amplitude detuning.
    - E2 (CHROMA=1): dQ x -4.98 +- 0.03, -25.69 +- 0.07, -52.50 +- 0.35e-5; y -4.00 +- 0.40, -21.24 +- 2.44,
      -45.88 +- 5.88e-5 at 1e8, 5e8, 1e9. -dQ/X x 68.8, 71.0, 72.6 m; y 78.1, 82.9, 89.6 m. No offset of
      about 2e-4 at 1e8: the offset form of H-ref is contradicted. dQ(1e8) minus the 2.5e9 to 5e9 line:
      x -1.00 +- 0.03e-5 (limit 0.03), y -0.49 +- 0.38e-5 (limit 0.44): the continuity criterion is missed in
      x. -dQ/X over 1e8 to 1e10 rises then falls (x 68.8, 71.0, 72.6, 68.0, 61.5, 60.2 m): neither
      pre-written branch holds.
    - Amplitude detuning of the v26.1 lattice (`get_amplitude_detuning_coefficients`, as `_set_lattice`,
      epsn 20 / 2 um, exploratory): det_xx -3.15e5, det_yy -5.15e5, det_xy -6.54e5, det_yx -6.57e5 1/m. Mean
      incoherent shift at 2J = 2 eps: x -3.9e-4, y -7.2e-4. Wake-off centroid tune minus the twiss tune:
      x -3.6e-4, y -2.6e-4. The detuning spread (about 4e-4 x, 7e-4 y) exceeds the coherent shift below about
      1e9 and is below it at 1e10.
    - H-det (proposed): the incoherent tune spread from amplitude detuning sets the wake-off centroid tune and its
      drift, and the centroid tune is not linear in N while dQ is comparable with the spread. Not yet tested.
  - E3 (tests H-det), approved by the user 2026-11-22: map, CHROMA=0, DETUNING=0, WAKE=0 at 1e10 and WAKE=1 at 1e8,
    1e9, 2.5e9, 5e9, 1e10, 3 seeds, otherwise as the fixed set (`submit_wake_beta_bench.sh e3`). H-det supported if the
    wake-off window drift is below 2e-5 in both planes, the wake-off tune is within 2e-5 of the twiss tune, and
    -dQ/X from 1e8 to 2.5e9 agrees within 2 seed std. Contradicted if the drift or the curvature remain.
    -dQ/X against <beta> reported only. The map-lattice criterion is redefined after E3, for approval.
  - E3 submitted on cc 2026-11-22 from dc94d16 (`code/logs/v23_step6_e3_submit.txt` there): 64602867 to
    64602878, 64602880 to 64602885.
  - E3 result (2026-11-22, scratchpad `step6/e3.py`, 3 seeds; inputs read back: map, chromaticity 0, detuning 0):
    - Wake-off drift x +0.01, -0.01, -0.07e-5; y -0.02, +0.02, -0.02e-5 (criterion below 2e-5: met; 1.4 to 3.0e-4
      with detuning).
    - Wake-off tune minus twiss x -1.5e-5, y +0.6e-5 (criterion within 2e-5: met; -3.6e-4 / -2.6e-4 with detuning).
    - -dQ/X x 58.163 +- 0.074, 58.428 +- 0.054, 58.799 +- 0.016, 58.499 +- 0.010, 58.743 +- 0.005 m; y 67.707 +-
      0.247, 68.679 +- 0.219, 70.593 +- 0.280, 68.856 +- 0.142, 69.136 +- 0.018 m at 1e8, 1e9, 2.5e9, 5e9, 1e10.
      Flatness from 1e8 to 2.5e9 (criterion 2 seed std): not met; x differences 0.27 to 0.64 m (limits 0.07 to
      0.11), y 0.97 to 2.89 m (limits 0.38 to 0.43). With detuning the spread over N was x 60.2 to 72.6 m.
    - <beta> 58.218 / 68.092 m (reported only): at 1e8, x -0.09 %, y -0.6 %.
    - Reading: amplitude detuning causes the wake-off drift and the offset of the reference tune (both gone with
      detuning off) and most of the N dependence. A residual N dependence of 0.5 to 1 % (x) and up to 4 % (y,
      peak at 2.5e9) remains, not explained. H-det as written (three criteria) is not fully supported.
- E4, new map-lattice test (bunch and comparison approved by the user 2026-11-22):
  - Question: with the detuning spread removed on both origins, do lattice and map give the same tune shift per
    unit kick at each N?
  - Bunch: emittances scaled by 0.01 (`--emit_scale`, new run option, recorded in config.json and
    inputs/epsnx, epsny). Detuning spread about 4e-6 (x) and 7e-6 (y), below dQ(1e9) of about 5e-4. Quantum
    excitation stays on: local map run, 5000 particles, emit_x 5.22e-12 to 5.37e-12 m in 128 turns (+2.8 %).
    The dipolar wake kick does not depend on the emittance.
  - Runs: map and lattice, CHROMA=1, detuning as the fixed set, WAKE=0 at 1e10 and WAKE=1 at 1e9, 5e9, 1e10,
    3 seeds, otherwise as the fixed set (`submit_wake_beta_bench.sh e4`): 12 map jobs (1 x 4 CPUs, 1 h), 12
    lattice jobs (4 x 28 CPUs, 3 h 30; step 6 lattice runs took 1 h 24 to 2 h 18).
  - Instrument check first: wake-off drift (last minus first 256-turn window) below 2e-5 on both origins and
    planes. If not met, E4 does not decide and is reported as such.
  - Pass: per plane and N, |r_lat(N) - r_map(N)| <= 2 sqrt(var_lat / 3 + var_map / 3), r = -dQ/X from the
    wake-off run of the same origin and seed. The test resolves the code before the fix: its gap was +10.4 /
    +38.1 m (step 6 control), not rerun.
  - Reported only: r against <beta>, r against N per origin, emittance growth over the run.
  - Submitted on cc 2026-11-22 from d79dd56 (`code/logs/v23_step6_e4_submit.txt` there): 64610675 to 64610698,
    map and lattice alternating (odd map, even lattice).
  - E4 result (2026-11-22, scratchpad `step6/e4.py`, 3 seeds; inputs read back: epsnx 2e-7, epsny 2e-8,
    chromaticity 1, emit_scale 0.01; map 8 to 14 min, lattice 1 h 48 to 2 h 26):
    - Instrument check: wake-off drift map x +0.04, -0.18, -0.86e-5, y -0.18, +0.09, -0.16e-5; lattice
      x -23.5, -29.5, -18.8e-5, y +0.21, -1.09, -1.00e-5. Not met on lattice x: E4 does not decide.
    - r = -dQ/X, for the record: map x 59.25 +- 0.57, 58.97 +- 0.12, 59.17 +- 0.06 m, y 69.58 +- 0.43,
      69.42 +- 0.18, 69.86 +- 0.02 m; lattice x 60.85 +- 1.15, 55.10 +- 0.56, 56.75 +- 0.32 m, y 68.46 +- 0.11,
      68.89 +- 0.25, 69.09 +- 0.04 m at 1e9, 5e9, 1e10. The pass inequality is missed in all six cells
      (x +1.60, -3.87, -2.42 m against limits 1.49, 0.66, 0.38; y -1.12, -0.54, -0.77 m against 0.51, 0.35,
      0.05). Not a verdict, since the instrument check failed.
    - Reported only: r / <beta> - 1, map x +1.8, +1.3, +1.6 %, y +2.2, +2.0, +2.6 %; lattice x +4.5, -5.4,
      -2.5 %, y +0.5, +1.2, +1.5 %. Emittance over 1024 turns: x +22.5 to +23.5 %, y -5.8 to -6.0 % on both
      origins.
    - Exploratory (wake-off, x, 256-turn windows): lattice Qx 0.2253 falling to 0.2251, centroid amplitude
      2.0 to 1.0 um; map Qx 0.22491 flat, amplitude 5.2 to 5.0 um. At nominal emittance (FIXED) lattice
      22 to 6 um, map 50 to 27 um. The lattice x drift and centroid decay persist at 1/100 emittance, so
      amplitude detuning does not explain them on the lattice. y is clean on both origins.
  - E4 follow-up, exploratory (2026-11-22, scratchpad `step6/optics/`): the lattice built by `_set_line_param`
    from the inputs of run 64610676 (detuning skipped, CPU context), twiss 4d and 6d with mean radiation.
    - Q'' (d2Q/ddelta2): x 726.3, y 25.2 (4d and 6d). `_set_map` passes dqx, dqy only; LineSegmentMap of
      xtrack 0.98.12 takes ddqx, ddqy. KNOWN_ISSUES 20 lists ddQx = 726 under the name "amplitude detuning
      of second order"; it is second-order chromaticity.
    - Toy model (`chrom2_toy.py`, not the code under test): zero emittance, coherent x offset, Q0 0.224999,
      Q' 1.989, Q'' 726.4, Qs 0.0338, sigma_delta 1e-3, NAFF on the e4.py windows. Window tunes 0.22533,
      0.22520, 0.22512, 0.22508, drift -25.2e-5, amplitude 0.95 to 0.45 x0; lattice E4 seed 1 0.22532,
      0.22517, 0.22512, 0.22508, drift -23.5e-5, amplitude 0.95 to 0.48 x0. With Q'' = 0 the toy is flat
      at 0.22500. Q'' predicts the lattice x wake-off drift and centroid decay; y is small (Q''y 25).
    - Initial centroid amplitude: alfx is -2.636 at the map kick point (drift_mb_dis_ss_b.a7.302..3) and
      about 0 at ip_1, where the lattice is observed. The jitter moves x only, so the amplitude is
      x0 sqrt(1 + alfx^2) = 2.82 x0 on the map and x0 on the lattice; std(mean_x) / std(mean_px) is 23 m
      (betx / sqrt(1 + alfx^2) = 23.0 m) on the map and 77 m on the lattice. This accounts for the 51 / 24 um
      item: same offset, action 7.9 times larger on the map.
    - Not explained: the lattice - map y gap (-0.5 to -1.1 m), the map r above <beta> by 1.3 to 2.6 %.
- E5, map with second-order chromaticity (approved by the user 2026-11-22; KNOWN_ISSUES 20 item pulled forward
  from step 9):
  - Change: `_set_map` passes dnqx = [qx, dqx, ddqx], dnqy = [qy, dqy, ddqy], ddq from the 6d twiss
    (726.39 / 25.14). dnq, since LineSegmentMap moves ddqx to first order when dqx is 0. CHROMA=0 zeroes
    all orders. Higher orders left out, measured at 1 sigma_delta (1e-3) from a fit to order 5 over +-3e-3:
    Q''' term 3.1e-6 (x) / 2.8e-6 (y), Q'''' term -2.7e-7 / 1.0e-7, against Q'' term 3.6e-4 / 1.3e-5.
  - Question: with Q'' on the map, does the map reproduce the lattice wake-off tune evolution, and do lattice and
    map then give the same r at each N?
  - Runs: the 12 e4 map runs at the new commit (`submit_wake_beta_bench.sh e5`), read against the e4 lattice
    runs (same inputs and seeds).
  - Model check first: per plane and 256-turn window, |Q_map - Q_lat| of the wake-off runs within
    2 sqrt(var_map / 3 + var_lat / 3). If not met in x, Q'' alone does not account for the lattice x drift and
    E5 does not decide.
  - Pass: the E4 criterion, per plane and N, |r_lat(N) - r_map(N)| <= 2 sqrt(var_lat / 3 + var_map / 3).
  - Reading: model check met and pass in x: the step 6 x gap was the map omission. Model check met and r still
    apart: a cause other than Q''. The y gap (-0.5 to -1.1 m in E4) is not expected to close from Q''y; if it
    stays, it is reported and tested separately.
  - Reported only: r against <beta> and N, window drift per origin.
  - Local check before submission (map, wake off, 1e10, seed 1, 50000 particles, 1024 turns): log reads ddqx
    726.39, ddqy 25.14; Qx windows 0.22526, 0.22512, 0.22503, 0.22497 (E4 lattice seed 1: 0.22532, 0.22517,
    0.22512, 0.22508; E4 map 0.22491 flat), amplitude 4.90 to 2.22 um. CHROMA=0 run: all orders zeroed.
  - Submitted on cc 2026-11-22 from de40478 (`code/logs/v23_step6_e5_submit.txt` there): 64613064 to 64613075.
  - Map tune offset, exploratory (2026-11-22, before any E5 data was read):
    - Wake-off window tunes minus twiss (0.225000 / 0.289999): E3 map (chromaticity 0) x -1.5e-5, y +0.6e-5;
      E4 map (chromaticity 1) x -8.5e-5, y -6.5e-5; E4 lattice y +1.0e-5 (Q''y sigma_delta^2 / 2 = 1.3e-5).
    - Detuning excluded: coefficients of the E4 lattice at the E4 and at nominal emittance agree within 0.5 %
      (det_xx -3.14e5 / -3.15e5, `optics/detuning.py`); mean shift at the E4 emittance -0.4e-5. Local map run
      with DETUNING=0: window tunes within 1e-5 of the run with detuning.
    - Mean delta from the phase_space samples, wake-off: map -3.26 to -3.33e-5, lattice +2.45 to +2.55e-5
      (6d closed orbit at ip_1: +2.46e-5, included in the 6d tune). U0 / (2 E) = 1.312 MeV / (2 x 20.0 GeV)
      = 3.28e-5. LineSegmentMap applies the chromatic phase with the entry delta, before the RF kick and the
      energy loss. Predicted map offset Q' <delta> = -6.5e-5 per plane, plus the E3 baseline: x -8.0e-5,
      y -5.9e-5, against -8.5e-5 / -6.5e-5 measured.
    - Consequence: a constant map tune offset in both planes. It cancels in r (same origin, same seed), and it
      fails the E5 model check as written, which compares absolute window tunes.
    - Amendment, approved by the user 2026-11-22 before E5 was read: the model check compares the window drift
      Q(w) - Q(w0) per plane between map and lattice, same limit; the absolute offset is reported only. Recorded
      in KNOWN_ISSUES 20.
  - Result (2026-11-23, 12 of 12 completed, inputs as E4: epsn 2e-7 / 2e-8, chromaticity 1, emit_scale 0.01):
    - Model check met in both planes. Drift map - lattice [1e-5], windows 1 to 3 (limit): x +1.52 (3.24),
      -1.25 (4.47), -5.74 (6.22); y +0.42 (0.58), +0.25 (0.41), +0.40 (0.86). Map x windows 0.22526, 0.22512,
      0.22503, 0.22496; lattice 0.22534, 0.22518, 0.22512, 0.22510. Absolute offset (reported only):
      x -8.9e-5, y -5.9e-5.
    - r [m], map / lattice, mean +- seed std, at 1e9, 5e9, 1e10:
      x 63.38 +- 0.77 / 60.85 +- 1.15, 56.17 +- 0.15 / 55.10 +- 0.56, 57.63 +- 0.07 / 56.75 +- 0.32;
      y 70.16 +- 0.43 / 68.46 +- 0.11, 69.51 +- 0.19 / 68.89 +- 0.25, 69.93 +- 0.01 / 69.09 +- 0.04.
    - Pass not met at any N in either plane: lattice - map x -2.53 (limit 1.60), -1.06 (0.66), -0.89 (0.38);
      y -1.70 (0.52), -0.63 (0.36), -0.84 (0.05).
    - Reading as designed: model check met, r still apart, a cause other than Q''.
    - Reported only: with Q'' the map x r follows the lattice N dependence (E4 map x was flat at 59.0 to
      59.3 m). The remaining gap has the same sign and a similar size in x and y at 5e9 and 1e10 (map above
      lattice by 0.6 to 1.1 m). r / <beta> - 1 [%] at 1e9, 5e9, 1e10: map x 8.9, -3.5, -1.0, y 3.0, 2.1, 2.7;
      lattice x 4.5, -5.4, -2.5, y 0.5, 1.2, 1.5.
  - E5 follow-up, exploratory (2026-11-23): bunch length and shape as a common factor in X.
    - X already uses each run's sigma_z, averaged over turns 0 to 1023 (`bench_wake_beta.read`).
    - sigma_z: map 0.5 % below lattice at every N (3.865 / 3.885 mm at 1e9, 3.914 / 3.934 mm at 1e10, seed
      std below 0.004 mm). Both shrink by 6 % over the run (first 64 turns about 4.0 mm, last 64 about 3.75 mm).
      Gaussian kappa map / lattice - 1: x +0.15 %, y +0.26 %, already inside X.
    - Shape, from phase_space zeta (200 samples x 5000 particles): excess kurtosis map -0.03 to -0.08, lattice
      0.00 to -0.04. Kick factor of the sampled density over a Gaussian of the same sigma_z: map 0.9973 to
      0.9995, lattice 0.9987 to 1.0004. The map - lattice shape difference is at most 0.07 % (x) and 0.15 % (y)
      and lowers the true map X, so it would lower map r. The gap is map r above lattice r by 1.6 to 4.2 % (x)
      and 0.9 to 2.5 % (y).
    - Excluded: sigma_z and bunch shape as the cause of the r gap (wrong sign, at most a tenth of the size).
      Script: scratchpad `step6/sigz.py`.
  - E5 follow-up, exploratory (2026-11-23): beta at the wake kick.
    - Both origins apply the wake as one thin kick per turn, table times <beta> / beta_local, beta_local from
      the same 6d twiss: the map kick point (64.81 / 31.31 m) or the lattice line end, ip_1 (77.06 / 71.25 m).
    - Test: a thin quadrupole knl[1] = +-2e-5 at the wake element, tunes by twiss (lattice 6d with mean
      radiation; map without excitation, 4d and 6d), beta_eff = 4 pi dQ / k. beta_eff equals the twiss beta
      within 1e-4 m on all three (inputs of run 64613064).
    - Excluded: beta placement and scaling of the wake kick. The gap is in the beam response, not the linear
      optics. Script: scratchpad `step6/optics/lens.py`.
  - E5 follow-up, exploratory (2026-11-23): tune instrument. r per 256-turn window, X per window from the
    window sigma_z (scratchpad `step6/rwin.py`).
    - r is not stationary on either model: across the four windows x moves by up to 24 m at 1e9, 9 m at 5e9,
      4 m at 1e10; y by up to 5.2 m. Both models follow the same pattern (y at 1e10: map 71.5, 70.2, 68.3, 68.3;
      lattice 70.5, 68.4, 66.7, 67.7).
    - y gap map - lattice positive in 12 of 12 windows (+0.2 to +2.0 m), beyond the window limit in 7.
      x gap beyond the window limit in 3 of 12 (+0.5 to +0.9 m), within it elsewhere.
    - Reading: the full-run NAFF does not make the y gap. One r over 1024 turns averages a response that
      changes over the run on both models; this is reported, not used in a verdict.
  - E5 follow-up (2026-11-23): map amplitude detuning, bound without runs.
    - Geometric emittance at the E4 inputs: 5.11e-12 / 5.11e-13 m (epsn 2e-7 / 2e-8, gamma 39139).
      Coefficients (`optics/detuning.py`): det_xx -3.14e5, det_yy -5.16e5, det_xy -6.55e5, det_yx -6.54e5.
      Mean detuning |det| <J>: x 1.6e-6 + 0.3e-6, y 0.3e-6 + 3.3e-6 (total x 1.9e-6, y 3.6e-6).
    - Gap in tune, (r_map - r_lat) X, with X at <beta> from bench_wake_beta: x 1.8e-5, 3.8e-5, 6.4e-5;
      y 8.7e-6, 1.6e-5, 4.3e-5 at 1e9, 5e9, 1e10.
    - The whole detuning shift is at most 0.41 of the y gap at 1e9, 0.23 at 5e9, 0.08 at 1e10, and at most
      0.10 of the x gap; it is present with and without wake, so only its change enters dQ.
    - Excluded as the cause of the gap at 5e9 and 1e10; at 1e9 it cannot account for more than 0.41 of it.
  - Lattice chromaticity: CHROMA=0 zeroes the map orders only (`_set_line_param`); a lattice CHROMA=0 run tracks
    at Q' = 2. A lattice test at Q' = 0 needs a sextupole rematch, which also moves Q'' and detuning; not done.
- E6, map at Q' = 0 (approved by the user 2026-11-23, option a of the E5 follow-up):
  - Question: does chromaticity change r on the map? If yes, the map excess over the lattice involves the
    chromatic coupling of the lumped map, and a lattice Q' knob (option b) is worth its cost.
  - Runs: the 12 E5 map runs with CHROMA=0 (all orders zeroed), same seeds, N 0 (wake off), 1e9, 5e9, 1e10,
    emittances x 0.01 (`submit_wake_beta_bench.sh e6`).
  - Metric: per plane and N, r_map(Q' = 0) - r_map(Q' = 2, E5), limit 2 sqrt(var_0 / 3 + var_2 / 3).
  - Reading: beyond the limit and toward the lattice r: chromatic coupling on the map makes part of the gap;
    option b next. Within the limit: chromaticity does not move map r, the gap is elsewhere, option b not run.
  - Prediction, written before E6 runs, from E3 (map, Q' = 0, DETUNING=0, nominal emittance; not the same
    configuration): y 68.68, 68.86, 69.14 m at 1e9, 5e9, 1e10, against E5 map 70.16, 69.51, 69.93 and E4
    lattice 68.46, 68.89, 69.09. x 58.43, 58.50, 58.74 m.
  - Reported only: r against <beta>, r per window, r_map(Q' = 0) - r_lat.
  - Submitted on cc 2026-11-23 from 38c6baa (`code/logs/v23_step6_e6_submit.txt` there): 64630608 to 64630619.
  - Result (2026-11-23, 12 of 12 completed in 6 to 18 min, scratchpad `step6/e6.py`; inputs read back:
    chromaticity 0, emit_scale 0.01):
    - r [m], map Q' = 0 / map Q' = 2 (E5) / lattice (E4), at 1e9, 5e9, 1e10:
      x 58.76 +- 0.60 / 63.38 / 60.85, 58.55 +- 0.09 / 56.17 / 55.10, 58.75 +- 0.02 / 57.63 / 56.75;
      y 68.67 +- 0.41 / 70.16 / 68.46, 68.86 +- 0.14 / 69.51 / 68.89, 69.14 +- 0.02 / 69.93 / 69.09.
    - Q' = 0 - Q' = 2, beyond the limit in all six cells: x -4.62 (1.13), +2.38 (0.20), +1.12 (0.08);
      y -1.49 (0.69), -0.65 (0.27), -0.80 (0.03).
    - Prediction from E3 met in y within 0.01 m at every N (68.68, 68.86, 69.14 m).
    - Reported only: map Q' = 0 - lattice, y +0.21 (limit 0.50), -0.02 (0.33), +0.04 (0.05), within at every N;
      x -2.09 (1.50), +3.45 (0.57), +2.01 (0.65), beyond at every N. Map Q' = 0 / <beta> - 1: x +0.6 to +0.9 %,
      y +0.9 to +1.5 %.
    - Reading as designed: y, chromaticity moves map r by 0.7 to 1.5 m, onto the lattice values; the y gap is
      the chromatic response of the map, which the lattice at Q' = 2 does not show. x, Q' = 0 moves map r toward
      the lattice at 1e9 only and away at 5e9 and 1e10; with Q'' on, the x gap is not a chromatic response of
      the map alone.
- E6 follow-up plan (approved by the user 2026-11-23): which chromatic response is right, map or lattice.
  - Lattice layout (v26.1): 8 superperiods of 11330.6 m, ip_1 to ip_8 in dispersion-free straights of about
    2 km; one RF cavity at s 79304.2 m, 10 m before ip_8. Lattice wake at ip_1; map kick point at s 78304.7 m.
    Per turn the map applies the whole chromatic phase with the entry delta, then RF and energy loss, then the
    wake; the lattice applies 7/8 of it before the cavity and 1/8 after, with the loss spread over the arcs.
  - Track A, segmented map (E7): `--map_segments k`, k = 1, 2, 4, 8, cuts at the IPs, k = 1 at ip_1. Per
    segment from the lattice 6d twiss: optics at both ends, phase advance, Q' and Q'' (twiss at +-delta), path
    length, energy loss, damping and excitation from its share of the radiation integrals. RF at the cavity
    (ip_8 boundary), wake at ip_1. Default stays the single map at the kick point. Validation before jobs:
    twiss of the segmented map gives Q, Q', Q'', beta at the IPs and Qs; local wake-off run against E5. Runs:
    the E5 set at Q' = 2 per k (36 map jobs). Metric: map y r against k, against the lattice r. Design and
    prediction written here before submission.
  - Track B1, Sacherer (`xwakes.wit.sacherer_formula`): mode 0, Hermite modes, impedance from the wake table
    over the spectrum of the 0.4 mm Gaussian; check at Q' = 0 against X first; output r(Q' = 2) / r(Q' = 0)
    at 1e9 (|dQ| / Qs about 0.01). No Q'': y only.
  - Track B2, Vlasov solver with mode coupling, for 5e9 and 1e10.
    - Xsuite has none (checked 2026-11-23): latest PyPI releases xsuite 0.69.2, xtrack 0.119.2, xwakes 0.2.13,
      xfields 0.28.2, xpart 0.23.25 searched for vlasov, delphi, circulant, mode coupling, tmci, eigenmode;
      only the Sacherer formula (identical to the installed xwakes 0.2.6) and DELPHI reference values in an
      xwakes test. The xsuite GitHub organisation holds no solver repository.
    - DELPHI (N. Mounet, N. Biancacci, D. Amorim; C++ and Python, CERN copyright): https://gitlab.cern.ch/IRIS/DELPHI,
      reachable with the CERN GitLab key. ABP code page lists Python 2.7 as a prerequisite; to check against the
      current repository. Other solvers named in the literature: NHTVS (A. Burov), GALACTIC; not yet located.
    - Before use: install, then reproduce a published DELPHI or Laclare result before any HEB number.
  - B1 result (2026-11-23, scratchpad `step6/b1.py`, optics of run 64610676):
    - `sacherer_formula` sums harmonics in blocks of 20 until a relative change of 1e-5 (hardcoded); with
      omega0 sigma_t = 2.7e-7 the HEB bunch spectrum spans about 1e7 harmonics, so the sum would stop early.
      The same expression is evaluated in the continuum limit (integral over omega), xwakes prefactor kept.
    - Check 1, Fourier convention: Z = i int W exp(-i omega t) dt reproduces the xwakes transverse resonator
      impedance within 5e-7 (opposite sign: error 2).
    - Check 2, Q' = 0 against X: -dQ/X = 34.721 m (x), 45.131 m (y), against R/Q 39.179 / 50.925 m; ratio
      0.88621 / 0.88623 in both planes and both sigma_z, equal to sqrt(pi)/2 = 0.88623 within 2e-5. A constant
      normalisation of the Sacherer m = 0 formula against the rigid kick (origin not derived here); it does
      not depend on Q' and cancels in the ratio below.
    - Prediction, mode 0, N 1e9 (|dQ| / Qs 0.007), chi 0.058: r(Q' = 2) / r(Q' = 0) - 1 = -0.16 % (y), -0.24 % (x,
      without Q''), the same at sigma_z 3.865 and 3.914 mm. Growth rate Im dQ +8.5e-6 (y), +1.2e-5 (x) per turn.
    - Against the runs at 1e9 (y): map +2.16 % (70.16 / 68.67 m, E5 / E6); lattice at Q' = 2 68.46 m, against
      the map at Q' = 0 68.67 m (-0.3 %, within the limit). Sacherer is consistent with the lattice and
      contradicts the map, in sign and size. Not tested: the lattice at Q' = 0; Q'' (25 in y); mode shape beyond
      the Hermite m = 0 assumption. At 5e9 and 1e10 Sacherer does not apply (mode coupling); B2.
  - B2 install (2026-11-23, laptop): DELPHI master 41432d3 (2026-09-24), clone in
    `_single_bunch_instabilities/DELPHI` (next to xsuite_heb). GSL 2.8 (Homebrew), gcc 15.2 gfortran, Apple g++; `make` in
    DELPHI/ builds libDELPHI.so with CPATH=/opt/homebrew/include, LIBRARY_PATH=/opt/homebrew/lib plus the
    gfortran lib dir. Run with the project venv (Python 3.11), PYTHONPATH=DELPHI_Python,
    DYLD_LIBRARY_PATH=/opt/homebrew/lib:DELPHI. `Tests/run_and_check_DELPHI.py`: all passed (PSB HOM, HL-LHC
    HOM, LHC RW, LHC BB TMCI, LHC BB matrix, LHC BB eta). These compare with stored outputs of DELPHI itself
    (regression), so an independent check is still due before any HEB number: low-intensity mode 0 at Q' = 0
    against the rigid-bunch shift (X R / Q), then a published mode-coupling threshold.
    - Published benchmark: E. Metral, M. Migliorati, CERN-2020-009 (MCBI 2019), p. 329 to 333, compares GALACTIC
      and PyHEADTAIL for a broadband resonator; machine parameters and thresholds are not stated in the text
      (figures only, water-bag bunch). Not usable as a numerical check as is. Independent checks used instead:
      the rigid-bunch limit at low N, and the E6 map runs at Q' = 0 (tracking).
  - Track A, segment parameters (2026-11-23, scratchpad `step6/optics/segments.py`, inputs of run 64610676):
    - Per superperiod (ip_k to ip_k+1, 11330.60 m): qx 46.0281, qy 35.4113, dqx 0.2486, dqy 0.2481, ddqx 90.79,
      ddqy 3.142; spread over the 8 below 4e-4 relative; sums give the 6d ring values (qx 368.22500, dqx 1.9892,
      ddqx 726.37). Q' and Q'' from 4d twiss at delta0 in +-2e-3, quartic fit of mu at the IPs.
    - Energy change on the radiating closed orbit: -164.0 keV per superperiod (U0 / 8, U0 1.31197 MeV),
      +1.148 MeV in ip_7 to ip_8 (cavity at s 79304.2 m).
    - Optics at the IPs alternate: odd IPs beta 77.06 / 71.25 m, even IPs 186.67 / 29.09 m, alpha below 6e-4,
      dx 2.9e-5 / 3.5e-5 m. Cuts at odd IPs (k = 1, 2, 4) give identical segments; k = 8 alternates
      odd-even, held by the two-ended LineSegmentMap optics.
    - Per-segment parameters for k segments: the sums over the superperiods they hold; energy loss,
      damping and excitation 1/k of the ring values; RF in the segment holding ip_7 to ip_8, at its end.
  - B2 result (2026-11-23, DELPHI 41432d3, scratchpad `step6/d1.py`, `d1grid.py`, `d1modes.py`; optics of run
    64610676; smooth beta R/Q, no Q'', no damper, Gaussian bunch, sigma_z of the E6 runs):
    - Input chain: kappa recomputed from the DELPHI impedance equals the table kappa within 1e-5; the d1 grid
      with linear interpolation gives the dense-grid integral within 5e-5 (x, y).
    - Check 1, rigid limit, N 1e8, Q' = 0: with one radial mode (lmax, nmax 0, 0) dQ / (-X R/Q) = 1.0000 (x, y).
      With radial modes the l = 0 eigenvalues are y 1.021, 0.128, 0.036, 0.007; x 1.006, 0.073, 0.020, 0.004.
      `tuneshiftm0` is the largest of them (`extract_between_bounds`), the dominant radial mode, 2.1 % (y) and
      0.6 % (x) above the rigid shift. Converged: (4, 4) to (6, 6) moves it by at most 4e-5.
    - Linear in N: the ratio moves from 1.0210 to 1.0216 (y) between 1e8 and 1e10 (|dQ| / Qs at most 0.08). No
      mode coupling at these N; the B2 premise for 5e9 and 1e10 does not hold.
    - r [m] at 1e9, 5e9, 1e10, Q' = 0: y 69.52, 69.53, 69.56; x 58.57, 58.59, 58.65. Q' = 2: y 69.42, 69.43, 69.46;
      x 58.43, 58.45, 58.51.
    - Check 2, against the E6 map runs at Q' = 0: y 68.67 +- 0.41, 68.86 +- 0.14, 69.14 +- 0.02, DELPHI above by
      0.85, 0.67, 0.42 m; tracking lies between the rigid value (68.09 m) and the DELPHI mode 0. x 58.76 +- 0.60,
      58.55 +- 0.09, 58.75 +- 0.02, DELPHI -0.19, +0.04, -0.10 m. Not met in y in absolute terms; cause not
      established (candidates: NAFF on the centroid mixes radial modes; radiation; one kick against smooth beta).
    - Chromatic change r(Q' = 2) / r(Q' = 0) - 1: y -0.15 %, x -0.24 % at every N; Sacherer (B1) -0.16 %, -0.24 %.
      Growth Im dQ at 1e9: y +8.9e-6, x +1.3e-5 per turn (Sacherer +8.5e-6, +1.2e-5).
    - Against the runs (y): map E5 / E6 - 1 = +2.2, +0.9, +1.2 %; lattice E4 / map E6 - 1 = -0.3, 0.0, -0.1 %.
      Two solvers agree on the chromatic change; consistent with the lattice, contradicts the map in y. x is
      outside the solver model (Q'' 726 on the lattice and the E5 map).
  - Track A implementation: `--map_cuts NAMES` (`MAP_CUTS=` in submit_tmci.sh), element names colon-separated in line order,
    the first at s = 0. One LineSegmentMap per pair of consecutive cuts, the last closing at s = C.
    - Per segment, from the 6d twiss with mean radiation: phase advance, optics at both ends (beta, alpha,
      dispersion), length. Q' and Q'' from the quartic fit of 4d twiss at delta0 in +-2e-3 at the cuts.
    - share = segment energy loss on the radiating closed orbit over U0 (the RF segment: U0 minus the loss
      elsewhere). It scales energy loss, damping, excitation and amplitude detuning; excitation amplitudes
      use beta at the segment exit. With cuts at IPs the share is 1/8 per superperiod. Splitting the ring
      detuning by share is an assumption (second-order sextupole terms are not additive); labelled, not
      tested.
    - RF: the segment that holds the cavity, applied at its end (LineSegmentMap order). Wake at s = 0, scaled
      with beta there (beta_end, as the lattice). Default without the option: unchanged.
    - Refused with ramp or IBS (both set up for one map at the kick point).
  - Track A validation (2026-11-23, laptop, inputs of an E5 run, scratchpad `step6/optics/segmap.py`):
    - Q'' by finite difference of the map tunes at delta0 +-1e-3: default 726.4 / 25.14; cuts ip_1
      726.4 / 25.15; ip_1, ip_8 722.8 / 25.02; all eight IPs 719.8 / 24.92 (ring 726.4 / 25.14). The segment
      inputs sum to 726.37 / 25.15, so the 0.5 to 0.9 % deficit with several segments comes from the map tracking,
      not the fit; candidate: delta changes between segments (loss, RF) within the turn. Not tested.
    - Tested (2026-11-24, laptop, scratchpad `step6/optics/qdd.py`, Q'' by central difference at h = 1e-3
      and 5e-4, same to 0.01): without energy increment, without damping, without both: unchanged (722.8 /
      25.02 for ip_1, ip_8; 719.8 / 24.92 for eight cuts). With the RF voltage also zero: 726.37 / 25.146 for
      both cut sets. Cause: twiss4d tracks the RF kick of the map; delta after the cavity segment depends on
      delta0 through the path length, so the segments after it see a scaled delta. A twiss4d measurement
      artifact, like the dqx reading above; the map chromatic inputs are exact.
    - Fractional tunes 0.22500 / 0.29000 for the default, ip_1 and ip_1, ip_8; 0.22496 / 0.28996 with eight cuts
      (static offset, cancels in dQ = Q(N) - Q(0); candidate: the sawtooth delta seen by each segment on top of
      the 6d phase advance, not tested). Qs 0.033859 in all cases. Beta at s = 0: 77.06 / 71.25 m with cuts.
    - Twiss dqx of any map with RF reads 2.035 / 2.031 (also the default map, E5). A bare LineSegmentMap with
      dnqx 1.9892 / 1.9850 gives twiss dqx 1.9892 frozen and 2.0351 with RF, while the finite difference at
      delta0 +-1e-4 gives 1.9892 / 1.9850 in both. xtrack takes the derivative against the mean delta of the
      off-momentum orbit; the map chromaticity is the input value.
- E7, segmented map (design, written before any run; awaiting approval):
  - Question: is the y excess of the map r over the lattice (E5) made by lumping the chromatic phase and the
    RF into one map at the kick point?
  - Runs: the 12 E5 map runs (Q' = 2, Q'' on, detuning on, emittances x 0.01, N 0, 1e9, 5e9, 1e10, seeds 1 to 3)
    for three cut sets: A1 `ip_1` (one map, at the lattice wake point); A2 `ip_1:ip_8` (RF at the cavity, 7/8 of
    the chromatic phase before it); A8 all eight IPs. 36 jobs, `submit_wake_beta_bench.sh e7`, same resources
    as E5 (E5: 6 to 18 min).
  - Metric: per cut set, plane and N, r_A - r_lattice (E4), limit 2 sqrt(var_A / 3 + var_lat / 3); and r_A -
    r_map (E5), same limit form.
  - Reading (y):
    - A1 within the limit of E4: the single map at the kick point makes the gap (optics of the point, wake
      scaling there); A2, A8 then confirm.
    - A1 as E5 and A8 within the limit of E4: lumping makes the gap; A2 says whether the RF position alone does.
    - A8 as E5: segmentation at IPs is not the cause; the next candidates are the chromatic map model itself
      (entry delta for the whole segment) against the lattice.
    - x reported only (Q'' 726, no solver reference).
  - Prediction: DELPHI and Sacherer give r(Q' = 2) = r(Q' = 0) (1 - 0.0015) in y. From E6, y 68.57, 68.76, 69.04 m
    at 1e9, 5e9, 1e10, against E4 lattice 68.46, 68.89, 69.09 and E5 map 70.16, 69.51, 69.93. The segmented
    map that reproduces the lattice chromatic response should give these values within the limits.
  - Submitted on cc 2026-11-23 (approved by the user): A1 from 2cf22c4, 64695485 to 64695496
    (`code/logs/v23_step6_e7_submit.txt` there); A2 and A8 from ac88f09 (colon separator, the comma was refused
    by xsh-submit), 64695508 to 64695531 (`code/logs/v23_step6_e7b_submit.txt`). Run code identical for A1.
  - Result (2026-11-23, 36 of 36 completed in 9 to 18 min, scratchpad `step6/e7.py`; inputs read back:
    chromaticity 1, emit_scale 0.01, detuning on, map_cuts as designed):
    - y, r [m] at 1e9, 5e9, 1e10, minus lattice (limit): A1 69.31, 69.63, 69.95: +0.85 (0.61), +0.74 (0.32),
      +0.86 (0.08), beyond at every N; A2 69.33, 69.50, 69.85: +0.87 (0.55), +0.62 (0.38), +0.76 (0.05), beyond at
      every N; A8 68.81, 69.23, 69.24: +0.35 (0.59), +0.35 (0.31), +0.15 (0.05), within at 1e9 only.
    - y minus map E5: A1 -0.85 (0.77), +0.11 (0.27), +0.01 (0.07); A2 -0.83 (0.73), -0.01 (0.33), -0.08 (0.02);
      A8 -1.35 (0.76), -0.28 (0.25), -0.69 (0.02).
    - Reading as designed (y): A1 as E5 at 5e9 and 1e10, so the kick point is not the cause; A2 as A1, so the
      RF position is not either. A8 removes 53 to 83 % of the gap to the lattice (59, 53, 83 % at 1e9, 5e9, 1e10) but stays beyond
      the limit at 5e9 and 1e10. None of the three designed readings holds in full: lumping the chromatic phase
      makes most of the y gap; a remainder of 0.15 to 0.35 m is not explained. Against the solver prediction
      (68.57, 68.76, 69.04): A8 above by 0.24, 0.47, 0.20 m.
    - Reported only, x, minus lattice: A1 -1.65 (2.12), +0.51 (0.66), +0.49 (0.43); A2 -1.03 (2.40), +0.56 (0.68),
      +0.73 (0.42); A8 -0.21 (3.98), +0.41 (0.81), +0.14 (0.45). Minus E5: A1 -4.17 (1.88), -0.55 (0.22), -0.40
      (0.23), beyond at every N. In x, moving the single map from the kick point to ip_1 already brings r to the
      lattice at 1e9 and 5e9; cause not established (the lens test showed the same linear beta at the kick).
  - The step 6 verdict stays FAIL until a new criterion is approved on these results.
- E8, 16 segments (design, written before any run; the user approved the next steps on 2026-11-24):
  - Question: does the y remainder of A8 over the lattice (+0.35, +0.35, +0.15 m) shrink with finer cuts?
  - Cuts: the eight IPs and, in each superperiod, the thin element nearest its midpoint (qts.a1.156,
    qts.a2.148, ..., qts.a8.148, 12.6 to 13.2 m from the midpoint), in line order. Laptop validation
    (`step6/optics/segmap.py`, 2026-11-24): fractional tunes 0.22495 / 0.28996 (as eight cuts), Qs 0.033859,
    beta at s = 0 77.06 / 71.25 m, Q'' 719.5 / 24.91 (the twiss4d RF artifact above). Per half superperiod
    Q' is x +1.05 / -0.80, y +2.03 / -1.78: the eight-cut map sees only their sum (0.25), so it lumps a
    chromatic phase excursion about eight times the net in y.
  - Runs: the 12 E5 map runs as in E7 (Q' = 2, Q'' on, detuning on, emittances x 0.01, N 0, 1e9, 5e9, 1e10,
    seeds 1 to 3), `E7_CUTS=<the 16 cuts> submit_wake_beta_bench.sh e7`; no code change.
  - Metric: as E7, r_A16 - r_lattice (E4) and r_A16 - r_A8, limit 2 sqrt(var_1 / 3 + var_2 / 3).
  - Reading (y):
    - A16 within the limit of E4 at 5e9 and 1e10: lumping the chromatic phase explains the gap; the map
      needs cuts at least at the half superperiods for the wake study.
    - A16 below A8 beyond the limit but still beyond the limit of E4: lumping explains part of the remainder;
      the convergence in k stays open.
    - A16 within the limit of A8: the remainder is not lumping; next candidates are the chromatic map model
      (entry delta for the whole segment) and the wake point.
    - x reported only.
  - Prediction: no quantitative model. If the remainder scaled as 1/k from A8 it would be about 0.08 m at
    1e10, against a limit of about 0.05 m: 1e10 is the only N where the scaling can be told apart.
  - Submitted on cc 2026-11-24 from 72de639, 64736482 to 64736493 (`code/logs/v23_step6_e8_submit.txt`).
  - Result (2026-11-24, 12 of 12 completed in 8 to 22 min, scratchpad `step6/e8.py`; inputs read back as
    designed):
    - y, A16 r [m] at 1e9, 5e9, 1e10: 68.71, 69.18, 69.17. Minus lattice (limit): +0.25 (0.92), +0.30 (0.37),
      +0.08 (0.07), beyond at 1e10 only. Minus A8: -0.09 (1.08), -0.05 (0.27), -0.07 (0.06), beyond at 1e10
      only. Against the solver prediction: +0.14, +0.42, +0.13 m.
    - At 5e9 A16 is within the lattice limit and A8 is not, with the same mean (-0.05 m): the wider A16 seed
      spread (0.20 against 0.12 m) widens the limit. Not an improvement.
    - Seed std at 1e10: A16 0.05 m, A8 0.01 m; cause not known.
    - Reading as designed (y): at 1e9 and 5e9 A16 is within the limit of A8 (remainder not lumping); at 1e10
      both differences exceed their limits by 0.01 m (partial). No designed reading holds cleanly. Going
      from 8 to 16 cuts moves r by at most 0.07 m, against 0.39 to 0.71 m from 1 (A1) to 8 cuts. A remainder of
      0.08 to 0.30 m over the lattice stays unexplained.
    - Reported only, x: A16 within the limits of the lattice and of A8 at every N.
- Found while designing E9 (2026-11-24): `--chromaticity 0` acted on the map only (all orders zeroed); a
  lattice run tracked at natural chromaticity while its inputs said 0, and `submit_tmci.sh` defaulted to
  CHROMA=0 against its own comment. No stored lattice run has chromaticity 0 (folder names on cc: 79
  lattice runs, none `_c0_`; run index of 2026-11-09, all sites: none).
  - Fix (user choice, 2026-11-24): chromaticity 0 matches Q' = 0 on the lattice with one factor per arc
    sextupole pair (k2f1, k2f2; k2d1, k2d2), tunes held; the map takes Q' and Q'' from the matched lattice.
    CHROMA defaults to 1. Changes results: map runs at chromaticity 0 now keep the matched Q'' (E1, E3, E6
    and the v22 tmci campaign had all orders zeroed; their code versions record it).
  - Laptop check (scratchpad `step6/optics/chroma0.py`, inputs of an E5 run): Q' 1.989 / 1.985 to -5e-5 /
    5e-6, tunes 368.22500 / 283.29000, factors 0.9956 / 0.9949, Q'' 724.4 / 34.1 (natural 726.4 / 25.1). Map:
    Q' -4e-5 / 3e-5, Q'' 724.4 / 34.2 by central difference with RF off.
- E9, map and lattice at Q' = 0 (design, written before any run; the user chose this test 2026-11-24):
  - Question: do map and lattice agree when Q' = 0? The y gap at Q' = 2 (E5, A8, A16) would then sit in the
    chromatic model of the map; if they disagree, the cause is not chromatic (wake point, smooth beta).
  - Runs: the E4 set at CHROMA=0 (Q' matched to zero, Q'' kept on both), default map at the kick point and
    lattice, emittances x 0.01, N 0, 1e9, 5e9, 1e10, seeds 1 to 3: 12 map jobs (1 x 4 CPUs, 1 h), 12 lattice
    jobs (4 x 28 CPUs, 3 h 30; E4 lattice took 1 h 48 to 2 h 26). `submit_wake_beta_bench.sh e9`.
  - Metric: per plane and N, r_map - r_lattice, limit 2 sqrt(var_map / 3 + var_lat / 3). Also reported:
    E9 map against E6 (Q'' zeroed), E9 lattice against E4 (Q' = 2).
  - Reading (y):
    - Within the limit at 5e9 and 1e10: the y gap at Q' = 2 comes from the chromatic model of the map
      (next: test it, e.g. entry delta for a whole segment).
    - Beyond the limit: a cause independent of Q'; next candidates the wake point and the smooth-beta
      scaling.
    - x reported only (Q'' 724 on both).
  - Prediction: E9 map close to E6 (68.67, 68.86, 69.14 m in y; Q''y 34 gives a tune spread Q''y sigma_delta^2 / 2
    of order 1e-5). No prediction for the lattice at Q' = 0; DELPHI at Q' = 0 (69.52 to 69.56 m) sits above the
    map tracking by 0.4 to 0.9 m, so it does not fix the absolute value.
  - Submitted on cc 2026-11-24 from dd3566e (approved by the user), 64739096 to 64739120
    (`code/logs/v23_step6_e9_submit.txt` there).
  - Result (2026-11-24, 24 of 24 completed, map 8 to 20 min, lattice 1 h 18 to 1 h 43; scratchpad `step6/e9.py`;
    inputs read back: chromaticity 0, emit_scale 0.01 on all 24; lattice log 64739097: Q' -2.8e-5 / -2.6e-7,
    Q'' 724.36 / 34.12):
    - y, r [m] at 1e9, 5e9, 1e10: map 69.43, 68.99, 69.23; lattice 68.86, 69.23, 69.28. Map minus lattice
      (limit): +0.57 (0.53), -0.23 (0.31), -0.05 (0.04); at Q' = 2 (E5 minus E4) it was +1.70, +0.63, +0.84.
    - Reading as designed (y): within the limit at 5e9; beyond at 1e10 by 0.01 m, with a gap of 0.05 m against
      0.84 m at Q' = 2. Neither designed reading holds strictly; at Q' = 0 the map-lattice gap is -0.23 and
      -0.05 m at 5e9 and 1e10 (+0.63, +0.84 at Q' = 2), so most of the Q' = 2 gap goes with the chromaticity.
    - Chromatic response, r(Q' = 2) - r(Q' = 0) in y at 1e9, 5e9, 1e10: lattice (E4 - E9) -0.40, -0.34, -0.19 m
      (limits 0.28, 0.38, 0.06); map (E5 - E9) +0.73, +0.52, +0.70 m. Solvers (B2, Sacherer): -0.15 % of r, about
      -0.10 m. The lattice has the solver sign, at twice the size at 1e10; the map has the opposite sign. Q''
      differs between the Q' = 2 and Q' = 0 runs (726 / 25 against 724 / 34): not separated.
    - Map E9 minus E6 (Q'' kept against zeroed), y: +0.76 (0.67), +0.13 (0.24), +0.09 (0.03). The prediction
      (E9 map close to E6) fails at 1e9 and 1e10.
    - Reported only, x: map minus lattice +2.38 (4.06), +0.70 (0.52), +0.33 (0.26), beyond at 5e9 and 1e10.
- T1, chromatic transport, map against lattice (laptop, design written before running; the user agreed
  2026-11-24):
  - Source read (xtrack 0.98.12, linesegmentmap.h): the map phase is 2 pi (q + sum dnq_i delta^i / i!) with the
    delta at the segment entry; no path-length term goes with it. That term would be of order 2 pi Q' J, about
    1e-11 m per turn at the E4 emittance: excluded by size. With the RF at one place, delta is constant over the
    turn in the lattice too, so on paper A1 and the lattice give the same chromatic phase per turn.
  - Test: no wake, no radiation, RF on. Lattice from `_set_line_param` (inputs of an E5 run, Q' = 2) and the
    A1 map (cut ip_1, energy increment and damping set to zero), same lag. Particles with y = 1e-6 m and
    (delta, zeta) = (0, 0), (1e-3, 0), (-1e-3, 0), 300 turns, observed at s = 0. Betatron phase per turn from
    normalised (y, py) with the twiss beta, alpha at s = 0; chromatic phase = phase minus that of the delta = 0
    particle. Same for x.
  - Metric: per-turn chromatic phase, map minus lattice, rms and mean over the turns, against the chromatic
    phase scale 2 pi Q' 1e-3 = 1.25e-2 rad. Also delta and zeta per turn, map minus lattice.
  - Reading: below 1 % of the scale: the chromatic transport agrees; the Q' = 2 gap comes from how the wake
    acts on the off-momentum particles (candidates: beta(delta) at the wake point, the z-delta correlation at
    the kick). Above: the map chromatic transport differs from the lattice, located by the per-turn series.
  - Result as designed (2026-11-24, scratchpad `step6/optics/t1.py`, `t1.log`): y map minus lattice mean
    +6e-6 / -5e-6 rad per turn (0.04 % of the scale), rms 1.5e-3 rad (12 %): above 1 %. x not usable: the
    script did not remove the off-momentum closed orbit (1 um amplitude against D delta).
  - New analyses after that result (not designed; scratchpad `t1b.py`, `t1b.log`, fits on `t1b_out.npz`):
    - Optics and closed orbit at each turn's delta (twiss4d grid): rms 1.2e-3 rad. Lattice beta at s = 0 moves
      by +-0.1 % (y), +-0.35 % (x) per 1e-3: beta(delta) at the wake point is small.
    - The delta0 = 0 particle is not synchronous (lag set for radiation, radiation off): delta rms 2.2e-4.
      Fitting the chromatic phase on both particles' delta: map y Q' 1.9851, Q'' 25.1, residual 3e-8 rad (the
      method recovers the map inputs); lattice y Q' 1.9826, Q'' 25.2, residual 8.1e-4 rad per turn (6 % of the
      scale); x lattice Q' 1.983 / 1.991, map 1.989, residual 4e-3 rad on the lattice, 4e-4 on the map.
    - Lattice, delta of turns k and k + 1 as regressors: Q' 1.77 and 0.21 (the cavity split, as A2 models);
      residual 7.8e-4 rad. Adding zeta: unchanged. Residual spectrum peaks at 0.4548, near 2 Qx(delta = 1e-3)
      = 0.4546; origin not established (candidate: x-y coupling through the sextupoles, both particles start
      at x = 1 um).
    - Reading: the A1 map reproduces the lattice chromatic tune per turn (Q' within 0.13 %, Q'' within 0.5 %);
      the lattice carries a per-turn y phase ripple the map lacks. Whether that ripple, or anything here,
      gives the opposite chromatic response of r (E9) is not shown.
- T1c, origin of the lattice y ripple (laptop, design written before running; the user agreed 2026-11-24):
  T1b with x = px = 0 for all particles (y = 1e-6 m as before); y only. Metric: residual rms of the lattice y
  chromatic phase per turn, fitted on both particles' delta (as T1b). Reading: below 10 % of 7.8e-4 rad, the
  ripple comes from the x motion (x-y coupling); about unchanged, it does not.
  - Result (2026-11-24, `t1c.py`, `t1c.log`, fit `t1fit.py`): lattice y residual 8.05e-4 / 8.10e-4 rad (T1b
    8.06e-4 / 8.10e-4), Q' 1.9826 / 1.9828, Q'' 25.2 / 25.3. Unchanged: the ripple does not come from the x
    betatron motion.
  - Correction to T1b: the map residual (3e-8 rad) shows the same spectral peaks (0.4548, 0.3846) as the
    lattice. The peaks belong to the series and the fit, not to the lattice; the link to 2 Qx is withdrawn.
    The origin of the lattice ripple is not established (candidates: off-momentum optics changing at the
    cavity within the turn; the per-turn normalisation of the measurement).
- Step 6 verdict proposal (2026-11-24; a criterion change after the results, a new analysis; needs the
  user's approval, the verdict stays FAIL until then):
  - Why the criterion changes: the written pass (map, lattice and analytic within the fit uncertainty) mixes
    the fix under test (wake beta normalisation, independent of Q') with the chromatic response of the map,
    which E5 to E9 show is a separate map-model issue. The analytic reference is off for a reason not found:
    DELPHI sits 0.4 to 0.9 m above the map tracking in y at Q' = 0 (B2 check 2). Stopping the search: the
    single-particle tests (T1, T1b, T1c) show the map chromatic tune per turn matches the lattice; no
    remaining laptop test separates the Q' = 2 cause, and the fix does not depend on it.
  - Proposed criterion: the beta normalisation is tested at Q' = 0 (E9, Q' matched to zero on both, Q'' kept),
    map against lattice, per plane and N: |r_map - r_lat| <= max(2 sqrt(var_map / 3 + var_lat / 3),
    T r_lat). T is a tolerance for the user to set; one basis is the known systematic of the wake table
    itself, the possible double subtraction of bellows in the RW dipole (1.7 % of the RW component, source
    check above). T is not derived from the physics of the step.
  - E9 against it (y, 1e9, 5e9, 1e10): +0.57 (limit 0.53, 0.8 % of r), -0.23 (0.31, 0.3 %), -0.05 (0.04,
    0.07 %). x: +2.38 (4.06, 4.0 %), +0.70 (0.52, 1.3 %), +0.33 (0.26, 0.6 %). With T = 1 %: y passes at every
    N; x fails at 5e9 (1.3 %). With T = 2 %: both planes pass at every N.
  - The Q' = 2 gap goes to step 9 as an open map-model item, with its measured size: map at the kick point (E5)
    +1.70, +0.63, +0.84 m in y over the lattice; one map at ip_1 (A1) +0.85, +0.74,
    +0.86 m in y over the lattice (1.2 %), eight IP segments +0.35, +0.35, +0.15 m, sixteen +0.25, +0.30,
    +0.08 m; map chromatic response r(Q' = 2) - r(Q' = 0) of the opposite sign to the lattice and the solvers.
  - Analytic (DELPHI, Sacherer): reported, not in the verdict.
  - Approved by the user 2026-11-24 with T = 2 % (both planes). Verdict: PASS. Step 6 passed (R-0016), tag
    v23.6. The Q' = 2 map-lattice gap is carried to step 9.
  - Also seen: initial centroid amplitude in x is 51 um on the map, 24 um on the lattice, for the same 0.1 sigma
    offset. To explain before any map-lattice comparison of amplitudes.

### Step 7: lattice ramp RF lag and wake window (13)

- RF lag follows the cycle on the lattice as on the map; wake window follows the bunch or covers the
  cycle.
- Benchmark: SR only lattice ramp, one particle and a bunch: stable zeta against (U0 + dE)/V of the turn;
  bunch inside the window over the cycle. Map vs lattice ramp agreement on emit_x, sigma_delta, sigma_z.
- Design (2026-11-24, written before any change or run; approved by the user 2026-11-24 with N 2.5e10 and
  1e11 in B7b):
  - Fix: on the lattice, the cavity lag follows the cycle with the lag program of the map (`_set_ramp`):
    lag = 180 - arcsin((U0 (E / E_inj)^4 + dE per turn) / V) in degrees, U0 from the 6d twiss with mean
    radiation at injection (E^4 checked to 1e-3 in the existing comment), one program computed once for both
    origins. The wake window (fixed cuts from the injected bunch, +-50 % margin) is left as is unless B7b shows
    the bunch leaving it.
  - Not changed, reported: the cycle file phi_s at injection (1.82 deg) against arcsin((U0 + dE) / V)
    (1.17 deg); both origins use the latter, from the lattice U0.
  - B7a, laptop, one electron, `cycle_Z_v261_hold4s`, lattice, mean SR, no quantum noise, wake off, started
    on the injection closed orbit: zeta per turn, stable zeta as the mean over each synchrotron period.
    Control: the same with the lag fixed at injection (KNOWN_ISSUES 13: +38 mm at flat top, peak +41 mm).
    Reference: the map with the same program. Pass: |stable zeta| below one wake slice width (window length /
    500 slices: 78 mm / 500 = 0.16 mm for the window of +-39 mm in KNOWN_ISSUES 13) over the whole cycle: a shift below one slice does not
    change the sliced wake. Cost: about 25000 lattice turns, one particle.
  - B7b, cc, bunch, lattice and map on `cycle_Z_v261_hold4s`, SR with quantum noise, wake on, IBS off,
    damper off, CHROMA=1, matched bunch, 20000 particles, N 2.5e10 and 1e11, seeds 1 to 3. At 1e11 the
    horizontal blow-up seen with wake (open, step 10) may move emit_x on both origins; it is read with the
    same criterion and reported as such if it fails there only.
    - Window: |mean_z| + 4 sigma_z inside the wake window at every recorded turn (4 sigma holds 99.994 % of a
      Gaussian), both origins.
    - Flat top (last 1 s of the hold, as step 2): emit_x, sigma_delta, sigma_z, lattice minus map within
      2 sqrt(var_lat / 3 + var_map / 3) (step 3 form).
    - Cost: lattice about 2.7 s per turn on 4 x 28 cores without wake (step 1), so about 19 h or more per
      seed with the wake; 6 lattice jobs, 6 map jobs. Wall time requested after a 300-turn lattice pilot
      with wake.
- B7a result, lattice (2026-11-25, laptop, scratchpad `step7/b7a.py`, inputs of E5 run 64613064):
  - Started at zeta = delta = 0 (not the closed orbit); stable zeta read as the 100-turn running mean
    (several synchrotron periods over the cycle). Final p0c 45.60 GeV in both runs: the ramp ran.
  - A first pass without `enable_time_dependent_vars` (script bug, the production `_track` sets it) did
    not ramp: both runs stayed within 12 um. Discarded.
  - Fix: max |stable zeta| 75 um (t = 3.5 s, end of the energy rise), -31 um at flat top. Below 0.16 mm:
    PASS.
  - Control (lag fixed at 178.830 deg): +40.3 mm peak (t = 3.5 s), +38.2 mm at flat top. KNOWN_ISSUES 13
    reproduced.
  - Map reference not obtained: the map with the ramp did not reach turn 1000 in 95 CPU min, against
    about 23 min for 200k particles over 25286 turns at v22.37 on cc (73 runs). A regression of the map
    ramp path since v22.37, under investigation on CRIANN (profile, then v22.37 against HEAD). The B7a
    map script also zeroed the noise by a direct write that the ramp expressions overwrite each turn;
    to fix before the map run.
  - A/B on CRIANN (2026-11-25, `submit_ramp.sh`, map, `cycle_Z_v261_hold4s`, 1000 particles, 300 turns,
    same node and image): v22.37 job 3396063 and v23 `de30bab` job 3396064 both took 31.4 s for turns 0
    to 100 with the kernel compilation; total 6 min 26 s and 10 min 36 s, the difference in setup (tune
    matching, twiss check, map from the 6d twiss). No regression of the production map ramp path. The
    B7a script slowness on the laptop is not explained and not pursued: B7b runs `run_simulation.py`.
- B7a map reference, changed design (approved by the user 2026-11-25, written before the run): production
  path on CRIANN instead of the script. Map, `cycle_Z_v261_hold4s`, 25286 turns, 1000 particles, quantum
  noise off (`GAUSSIAN_NOISE=0`, amplitudes zero at the source), mean SR. Reference value: bunch mean zeta
  per turn, 100-turn running mean, read as the lattice. Without noise the bunch filaments around the
  synchronous phase, so its mean follows the stable zeta. Same pass threshold, 0.16 mm, reported as a
  reference for the map lag program.
- B7a map result (CRIANN job 3397662, `2183d23`, 11 min; noise off confirmed: sigma_z and sigma_e damp to
  2e-8 m and 3e-9 at flat top): max |stable mean_z| 0.233 mm (t = 3.5 s), -0.199 mm at flat top. Above
  0.16 mm. Lattice minus map: up to 0.19 mm. The map stable phase sits about one wake slice from the lattice
  one at flat top, where the energy gain is zero, so the offset is not from the ramp term of the lag
  program. Open, not part of KNOWN_ISSUES 13 (lattice); cause to find before B7b compares the two origins.
- B7c, map offset (design 2026-11-25, approved by the user, written before the run): the map of B7a frozen
  at t = 0 (injection) and t = 7.0 s (flat top, energy constant), time-dependent vars off, noise off; one
  CRIANN job, scratchpad `step7/b7c.py`. Printed: map V, lag, energy increment, damping diagonal;
  V sin(lag) + dE (zero by construction of the lag program); one particle, 20000 turns, mean zeta of the
  last 5000 turns, damping on, then off.
  - Reading: frozen flat top at -0.2 mm with damping on: the map RF or SR model at fixed energy
    (hypotheses: energy increment and RF on different references, RF phase convention). Near 0: the
    offset comes from the ramp handling (time-dependent update). Damping off moves the value: the damping
    term shifts the equilibrium.
  - Prediction (derived from the xtrack 0.98.12 kernel `linesegmentmap.h`, written while B7c ran, before
    its output): the map applies half slip, RF kick, half slip, then the energy increment, then the
    damping p -> (1 - r) p with r = damping_factors[5, 5] offset from 1. The fixed point needs zero net slip
    (delta after the RF = -delta before) and delta back after the damping. Solving: V sin(phi) = U0 2 (1 - r)
    / (2 - r), about U0 (1 - r / 2). The damping acts on the delta offset that the lumped loss leaves at the
    map exit and takes r U0 / 2 per turn, which the RF does not supply at the lag of the program. So: damping
    on, frozen flat top, the offset of B7a; damping off, about zero. Offset size: dzeta = (U0 r / 2) /
    (V |cos phi| 2 pi f / c), to compare with B7c from its printed V, lag, U0, r.
- B7c result (CRIANN job 3397970, 20 min):
  - Map values as intended: V sin(lag) + dE = 1e-8 eV at both times; noise zero.
  - Frozen flat top (45.60 GeV, V 57.715 MV, lag 142.098 deg, U0 35.455 MeV, r 1.556e-3), damping on:
    -0.1988 mm, the B7a value (-0.199 mm). Frozen injection: -13.9 um. The offset exists at fixed energy:
    not the ramp handling.
  - Damping off: -0.133 mm mean of an undamped oscillation of 5.5 mm peak to peak (started at delta = 0,
    away from the fixed point); the mean of a nonlinear oscillation is biased, so this run does not read.
  - The prediction above was incomplete: the damping term alone gives -36 um at flat top. A 1D emulation
    of the kernel order (half slip, RF, half slip, loss, damping) with the run alpha_p 9.2375e-6 and C
    90644.84 m gives -0.1984 mm at flat top and -13.2 um at injection (B7c -0.1988 mm, -13.9 um). Two
    first-order terms add to -0.1989 mm and -13.8 um:
    - Observation point (-0.163 mm at flat top): the lumped loss leaves delta = +U0 / (2 E) between the
      RF kick and the loss; the half slip after the RF moves the zeta read at the map exit by
      -eta L U0 / (4 E) from the zeta at the RF. The lattice has the same kind of term from its delta
      sawtooth, -eta L (U0 / E) x (1 - x) / 2 for a linear sawtooth with the RF at a fraction x of the
      ring from s = 0; its -31 um would need x about 0.1 (consistent, cavity position not checked).
    - Damping (-36 um): the map damps p towards 0 after the lumped loss, so it acts on the +-U0 / (2 E)
      offset and takes U0 r / 2 per turn (0.08 % of U0) that the lag program does not supply. RF phase
      error 0.035 deg at flat top.
  - Reading (proposal for the user): the map offset is explained to 0.2 % by the lumped model. Neither
    term moves the bunch relative to the wake window (+-39 mm) by more than 0.2 mm; the energy balance
    error shifts the synchronous phase by 0.035 deg. The step 7 pass criterion stays on the lattice
    (PASS); the map stable zeta is recorded with this explanation. The damping term (damp around the
    local delta of the lumped loss) goes to the step 9 list of map-model limits.
  - Reading approved by the user 2026-11-25.
- B7b pilot (2026-11-25, written before the run): CRIANN instead of cc (4 x 28 cores start at once on
  `tcourt`; cc `htc` takes one node per job). `submit_ramp.sh` gains CHROMA and BUNCH (defaults unchanged:
  natural, unmatched) so B7b runs matched. One lattice job, B7b parameters, N 1e11, seed 1, 300 turns,
  4 x 28 CPUs, 64G, 1 h 30. Read: setup time and seconds per turn with the wake, MaxRSS; they size the 12
  B7b jobs (wall time about 1.5 times 25286 turns at the measured rate). No physics read.
- B7b pilot result (CRIANN job 3402914, `97a4ed8`, 32 min, one seed, one job: an observation):
  - Cost: setup 10 min, tracking about 4.3 s per turn on 4 x 28 cores with the wake (300 turns in 21 min,
    kernel compilation included). 25286 turns: about 30 h; 1.5 times gives 45 h, inside the 48 h of
    CRIANN `court`. MaxRSS not reported by CRIANN sacct (as on 2026-11-02).
  - Not read as physics, recorded because it bears on the B7b design at 1e11: rank 0 kept 2775 of 5000
    particles at turn 300. emit_x grew from 5.1e-10 to 1.8e-8 m by turn 100 (x 35), emit_y unchanged;
    mean_z moved to +10 mm in 10 turns and oscillates (+-1.4 to +10 mm). |mean_z| + 4 sigma_z stays
    below 35 mm, inside the +-39 mm window, over the 300 turns. Correction (2026-11-25, B7b map read):
    the window of this run is not +-39 mm. The code cuts at the initial bunch extremes -+ 50 % of their
    span (`fixed_cuts`, utilities62.py:1776); from the first recorded turn (5000 of 20000 particles, so
    slightly narrow) it is [-28.0, +29.7] mm. mean_z + 4 sigma_z reaches 37.9 mm (turn 134) and is
    outside on 47 % of the 300 turns: the pilot bunch leaves the window at 1e11. The horizontal blow-up is the open step 10
    item, here on the lattice with losses.
- B7b, changed design (approved by the user 2026-11-25, after the pilot, before any B7b run): CRIANN.
  2.5e10 as designed, 3 lattice and 3 map jobs: the step 7 read. 1e11: the 3 map jobs first; the 3 lattice
  jobs decided after the user reviews them. Same parameters and criteria. `submit_ramp_window_bench.sh`
  n25, n100map (n100lat held). Lattice 4 x 28 CPUs, 64G, 45 h; map 1 x 4 CPUs, 16G, 4 h.
- B7b map results (CRIANN, `ae016de`):
  - Window: the actual window per run (as in the pilot correction) is about [-28, +30] mm, so the slice
    width is 0.11 to 0.12 mm, not 0.16 mm; the B7a lattice maximum (75 um) stays below it.
  - 2.5e10, jobs 3403223, 3403225, 3403227 (18 min each, 25286 turns): mean_z + 4 sigma_z at most
    20.3 mm, mean_z - 4 sigma_z at least -16.4 mm (turns 354 to 428, the injection transient); inside the
    window on every turn, all three seeds. Flat-top values wait for the lattice jobs.
  - 1e11, jobs 3403228, 3403229, 3403230: all three stopped by the NaN check of `_track` in turns 4700 to
    4800 (injection plateau). The map has no aperture: an unstable particle grows until its x overflows.
    The statistics before the stop were not written (checkpoint at turn 0 only; `_write_turns` is
    collective and the check raises on one rank), so the output holds no turns.
  - Fix (approved by the user 2026-11-25, `b60eedd`): the non-finite check is decided on all ranks and
    the turns before the chunk are written first. 1e11 map reruns, full cycle requested (jobs 3403318,
    3403319, 3403320, same seeds): all stopped in turns 4700 to 4800 with 4700 turns written (fix works).
  - 1e11 map, three seeds: the bunch leaves the window at turn 8 or 9 (mean_z + 4 sigma_z above the head
    cut; mean_z +9.8 mm at turn 10) and is outside on 64 to 77 % of the 4700 turns; emit_x doubles at turns
    64 to 80, x 10 at 79 to 96; overflow at turn 4700 to 4800. Same sequence as the lattice pilot.
    The bunch leaves the window before the horizontal blow-up starts: of the two explanations (the
    longitudinal wake shift alone pushes the bunch against a window set on the unshifted bunch; the
    instability drives it out), the order of events supports the first. It does not decide whether the
    blow-up is physical or an artefact of the wake missing for the particles outside the window.
    Discriminating run (proposal): the same 1e11 map runs with a window covering the shifted bunch. Blow-up
    gone: artefact of the window; blow-up unchanged: physics for step 10. Per the step 7 design, the bunch
    leaving the window at 1e11 calls for the window fix (KNOWN_ISSUES 13, second half).
  - B7d, window test (approved by the user 2026-11-25; written before the run): the three 1e11 map runs
    (same seeds, `submit_ramp_window_bench.sh` parameters, 4700 turns) with the window margin 1.0 instead of
    0.5 and 750 slices instead of 500 (same slice width: the window scales as 1 + 2 margin). Window about
    [-44, +45] mm; the 1e11 bunch reaches +33.8 / -20.3 mm before the blow-up (turns 0 to 59). New
    parameters `--wake_margin`, `--wake_slices` (`submit_ramp.sh` WAKE_MARGIN, WAKE_SLICES; defaults 0.5 and
    500, unchanged); the margin attribute existed but the code used a literal 0.5. Read: turn where
    emit_x doubles, and whether the bunch stays inside. Blow-up gone or delayed past 4700 turns: window
    artefact, the window fix goes into step 7. Doubling at turns 64 to 80 as before: physics, step 10.
  - B7d result (CRIANN jobs 3403401 to 3403403, `c7bed89`, 12 min each): windows [-45.5, +45.3],
    [-51.4, +52.9], [-46.3, +46.1] mm, 750 slices. The bunch stays inside (mean_z + 4 sigma_z at most
    35.6 mm, mean_z - 4 sigma_z at least -21.8 mm). emit_x doubles at turns 64, 80, 72 and x 10 at 79, 96,
    86: the same turns as with the default window (seed by seed); overflow again before turn 4800. By the
    criterion written before the run: the blow-up is physics, step 10. The default window cuts only the 4
    sigma tails at 1e11, which leaves the dynamics unchanged to the turn.
- B7b lattice results, 2.5e10 (CRIANN jobs 3403222, 3403224, 3403226, `ae016de`, 35 to 36 h, 25286 turns,
  5000 of 5000 particles per rank kept; scratchpad `step7/b7b.py`; windows rebuilt from the turn-0
  phase-space sample as in the map read):
  - Window: lattice [-28.0, +29.7], [-29.0, +26.6], [-29.2, +29.0] mm; mean_z + 4 sigma_z at most +20.5 mm,
    mean_z - 4 sigma_z at least -16.6 mm; inside on every turn, all seeds, both origins: PASS.
  - Flat top (last 3307 turns, 1 s), lattice minus map (limit):
    - emit_x 1.19040e-10 against 1.19789e-10 m: -0.63 %, -7.5e-13 (9.96e-13): PASS.
    - sigma_delta 3.77418e-4 against 3.77092e-4: +0.09 %, +3.3e-7 (6.6e-7): PASS.
    - sigma_z 3.37663 against 3.37133 mm: +0.16 %, +5.3 um (2.6 um): FAIL.
  - Step 7 verdict as written: FAIL (sigma_z).
  - Exploratory reading (not part of the criterion): flat-top mean_z lattice +3.190 mm, map +3.016 to
    +3.021 mm: the map sits 0.17 mm behind, the lumped-loss offset of B7c (item 9.8, -0.163 mm). In RF
    phase that is +2.85 mrad at 800 MHz, further from the crest above transition (phi_s 142.1 deg), so the
    map sees a steeper RF slope: sigma_z scales as (V |cos phi_s|)^-1/2, predicted map shorter by
    0.5 tan(37.9 deg) 2.85e-3 = 0.11 %, observed 0.16 %; same sign. sigma_z / sigma_delta: lattice 8.9467 m
    (seed std 0.0004), map 8.940 m (0.008): +0.07 %, inside its seed limit. The lattice lag fix itself
    (B7a, stable zeta 75 um at most) predicts no sigma_z change above 2e-4.
  - Correction (2026-11-27, before any run): the RF-phase reading above is withdrawn. A lag offset moves
    the bunch in zeta at the same RF phase (the energy balance fixes the phase), so the proposed lag test
    could not discriminate; and B7c attributes most of the map offset to the observation point (half slip
    after the RF), only -36 um (damping term) to a phase shift: 0.02 % on sigma_z. Not run.
  - Option A, observation point (approved by the user 2026-11-27; exploratory, scratchpad
    `step7/b7b_obs.py`): the map exit is half a turn of slip from its RF (xtrack 0.98.12
    `linesegmentmap.h:229-265`: half slip, RF, half slip), the synchrotron waist; the lattice monitor at
    ip_1 is 11340.6 m after the cavity. With one RF kick per turn, beta_s(s) = beta* + (eta (s - C/2))^2 /
    beta*: sigma_z at the lattice monitor is 1 + 6.16e-4 times that at the waist (eta 9.2375e-6, beta*
    8.9403 m from the map, uniform slip per unit length assumed).
    - At the same point: sigma_z / sigma_delta lattice 8.9411 m, map 8.9403 m (1e-4 apart): the bunch
      shapes agree. sigma_z lattice minus map 3.22 um (+0.096 %), limit 2.56 um: still beyond. The
      remainder equals the sigma_delta difference (+0.086 %), which passes its own limit (0.18 %).
    - The sigma_z limit is tighter than the sigma_delta one because the 1 s means of sigma_z scatter less
      over seeds (map 0.06 %) than those of sigma_delta (0.15 %); cause not examined.
  - Step 7 verdict as written stays FAIL until the user decides.
  - Whole cycle, bunch generation (2026-11-27, user question; exploratory, scratchpad
    `step7/b7b_cycle.py`, V23 Evidence Board entry "step7-injection"):
    - Source (xpart 0.23.7, `generate_longitudinal.py`): lattice and map take the same linear matching
      (sigma_z below 0.03 lambda_RF), centred at zeta = 0; collective elements, the wake included, are
      ignored. Turn-0 moments equal the inputs on both origins.
    - The bunch starts 1.84 mm off its equilibrium on both origins: mean_z oscillates about +1.84 mm
      (Haissinski +1.838 mm at 2.5e10, R-0015), 3.7 mm peak. sigma_z and sigma_delta breathe +-5 %, more on
      the lattice (3.93 to 4.38 mm against 3.95 to 4.26 mm), out of phase with the map. No equilibrium on
      the 20 GeV plateau.
    - sigma_z lattice / map - 1: about 0.8 % on the plateau (outside the seed band; observation point
      derived 0.3 %), 0 to 0.45 % at flat top.
    - Not shown: that the plateau gap comes from the generation, and that the injection offset leaves no
      trace at flat top. Proposed P3: the 2.5e10 map runs generated at mean_z +1.84 mm, same seeds.
      Closed by the user 2026-12-15, not run: superseded by rung 5 (R-0019); the bunch generator start offset
      is the same on both origins.
  - Equilibrium (2026-11-27, user question; scratchpad `step7/b7b_equil.py`, board entry
    "step7-equilibrium"): settings read from the outputs (wake, SR with quantum excitation; IBS, SC,
    damper off). Time axis 25286 x 302.36 us = 7.65 s. Injected sigma_delta 1e-3 and emit_x 5.1e-10 m are
    6 and 22 times the 20 GeV equilibrium; tau_s 4.61 s, tau_x 9.22 s (amplitude, run inputs): the 2.8 s
    plateau is a damping transient. emit_x follows a radiation + adiabatic model within 1.5 % at 2.75 s;
    sigma_delta 4 % above a radiation-only model (not attributed). Flat top (tau_s 0.39 s, about 10
    damping times): sigma_delta / table equilibrium 1.0036 lattice, 1.0027 map; emit_x 0.998, 1.005.
- Found while designing B7e (2026-11-27): `--gaussian_noise 0` did not reach the lattice. `_set_radiation`
  and the IBS setup always set `configure_radiation(model='quantum')`; the flag only zeroed the map noise
  and the lattice coupling-noise element. Fix: the lattice radiation model is 'quantum' with
  gaussian_noise, 'mean' without. No indexed lattice run has gaussian_noise 0 (run index of
  2026-11-09): no stored result changes.
- B7e, SR only (requested by the user 2026-11-27; written before any run):
  - Question: without the wake, do lattice and map agree at flat top, with quantum excitation on and off?
    Does the B7b flat-top sigma_z gap (+0.16 %, with wake) remain without it?
  - Runs: CRIANN, as B7b (hold4s cycle, matched bunch, 20000 particles, CHROMA=1, IBS, damper off, seeds
    1 to 3) with WAKE=0, GAUSSIAN_NOISE 1 and 0; lattice and map: 12 jobs. `submit_ramp_window_bench.sh
    b7e`. Lattice 4 x 28 CPUs, 64G, 1-05:00:00 (2.7 s per turn without wake, step 1: about 19 h);
    map 1 x 4 CPUs, 16G, 4 h. N stays 2.5e10 (no effect without wake).
  - Quantum on: flat top (last 1 s), lattice minus map within 2 sqrt(var_lat / 3 + var_map / 3) for
    emit_x, sigma_delta, sigma_z (the B7b criterion). Reported: values over the table equilibrium.
  - Quantum off: no equilibrium; the beam damps all through. Metric: sigma_z lattice / map and
    sigma_z / sigma_delta per origin over the flat top. Without quantum noise the seed scatter is that
    of the initial bunch only, so the observation-point factor is measured with little noise.
  - Predictions: without the wake the stable zeta of both origins is near 0 (B7a), no injection offset.
    Observation point (derived): sigma_z lattice / map - 1 = +6.2e-4 at flat top for both quantum
    settings, sigma_delta equal. Quantum on: if the B7b remainder (+0.1 %) came from the wake, the gap is
    the observation-point factor only. Quantum off: sigma_delta and emit_x follow the radiation-only
    damping model (board entry "step7-equilibrium") on both origins.
  - Figures on the V23 Evidence Board: the B7b panels (cycle, flat top, ratios) for each quantum setting.
  - Smoke (laptop, 4 turns, quantum off): map and lattice log `Radiation configured (model=mean)`, 2000 of
    2000 particles. Submitted on CRIANN 2026-11-27 from dfb520c (go: the user's request): jobs 3406668 to
    3406679, in pairs lattice / map; quantum on seeds 1 to 3 (3406668 to 3406673), off (3406674 to
    3406679).
  - Wall time (2026-11-27 21:00): maps done in 14 to 16 min. Lattice wrote 2800 turns in 3 h 56 after
    setup, about 5.1 s per turn, the B7b rate (35 to 36 h): the wake was not the cost, and the 19 h
    estimate above was wrong (the pilot 3402914 gave 4.3 s per turn). The 1-05:00:00 limit ends near
    turn 20500, before the flat top (from turn 21979). `submit_ramp.sh` checkpoints on USR1 300 s
    before the limit and resubmits with the same request (resume checked in step 1, B1): one second
    segment of about 7 h per lattice job.
- Fixed energy, exploratory (2026-11-27, user question "does the lattice/map gap show only with the
  ramp?"; step 6 E9 data, cc 64739096 to 64739120, 20 GeV, ramp off, 1024 turns; scratchpad
  `step7/e9_fixed.py`, board entry "step7-fixed-energy"):
  - The gap exists without the ramp and without the wake: sigma_z lattice / map - 1 = +0.45 %, +0.44 %
    (N 0, seeds 1, 2, last 256 turns), sigma_delta +0.11 %.
  - Lattice sigma_z breathes at 2 Qs by +-4.3 %, map +-0.6 %. Same Qs (0.03381 / 0.03377), same
    generated beta = sigma_z / sigma_delta (3.948 / 3.947 m), both upright at turn 0 (corr 0.010 /
    -0.011).
  - Model (derived): one RF kick per turn, the matched ellipse is upright only at the waist (map exit).
    The lattice starts and observes at ip_1, d = 33982 m before the waist: alpha_s = a = eta d / beta* =
    0.0795. The upright generated bunch is mismatched on the lattice: swing +-a/2 = 4.0 %, turn-averaged
    corr(z, delta) a, sigma_z gap 3a^2/4 = 0.47 % (a^2/2 observation point, a^2/4 mismatch), sigma_delta
    gap a^2/4 = 0.16 %.
  - Measured against it: corr(z, delta) over 200 phase-space samples +0.0799 +- 0.0035 (lattice),
    +0.0010 (map); sigma_z gaps 0.36 to 0.45 % (all N, seeds 1, 2), sigma_delta 0.06 to 0.15 %.
  - Open: seed 3 generates a 1.0 % longer bunch on the lattice than on the map (turn 0); sigma_delta
    gaps 0.01 to 0.10 % below a^2/4; the B7b plateau gap beyond 0.47 % (about 0.3 %, wake on).
  - Consequence: every lattice run starts with a longitudinal quadrupole oscillation (+-4 % at 20 GeV,
    +-1.8 % at 45.6 GeV), damped in a few tau_s. Map runs are not affected. Fix (to decide): generate
    with the lattice alpha_s at the start point, or start the lattice line at the waist.
- Matched generation fix, B7f (user go 2026-11-27, "check and correct so that we have the same
  behaviour between map and lattice"; written before any run):
  - Fix: `_set_bunch`, bunch 'matched': `build_particles` with x, y, zeta normalised coordinates and the
    6d W matrix of the generating line (xpart linear matching built an upright ellipse with sigma_delta
    = sigma_z / |bets0|). gemitt_zeta = sigma_z^2 gamma_s, gamma_s = W[5,4]^2 + W[5,5]^2 at the start:
    sigma_z is the length at the synchrotron waist, same emittance on both origins; at the map exit
    (alpha_s = 0) it equals the old emittance. zeta and delta normals drawn once per seed for both
    origins. 'unmatched' unchanged (same draws, same numbers).
  - Tag (user, 2026-11-27): the physical injected bunch is the linac bunch after the transfer lines,
    unmatched to the booster. 'matched' is an idealised start. The injection point and the transfer-line
    optics are not modelled. In the code (`_set_bunch`), KNOWN_ISSUES 23.
  - Centring (deliberate): 'unmatched' sits on the reference (zeta 0, delta 0), the linac bunch at
    nominal energy and timing; 'matched' sits on the radiating closed orbit. Without taper the unmatched
    bunch starts delta_co off and oscillates at Qs with amplitude beta_s delta_co (rung F: 2.9e-4,
    1.97 mm), part of the physical injection.
  - Limit of the claim (user): matching both origins removes the start-up mismatch at fixed energy; it
    does not show that this mismatch is the cause of the ramp sigma_z gap (B7b). That needs the ramp
    repeat after the fix.
  - Check 1, generation (laptop, no tracking): from the generated particles, alpha_s, beta_s, gemitt
    against the W matrix of each line: lattice alpha_s = 0.0795 +- 3 % (derived a), map |alpha_s| below
    0.005; gemitt equal on both origins within 2 / sqrt(N) (sampling); beta_s gamma_s - alpha_s^2 = 1
    within 1e-6 from W.
  - Check 2, benchmark (CRIANN, as E9: `submit_tmci.sh`, 20 GeV, CHROMA=0, EMIT_SCALE=0.01, jitter
    0.1, 50000 particles, 1024 turns, WAKE=0, seeds 1 to 3, lattice and map; 6 jobs, lattice 4 x 28,
    3 h 30, map 1 x 4, 1 h): pass if (a) lattice sigma_z swing over the first 100 turns at most 1.5 times
    the map swing (E9: 7.3 times); (b) turn-averaged corr(z, delta) on the lattice within 0.01 of a
    (matched: the ellipse stays tilted at a, now from turn 0), map within 0.01 of 0; (c) turn-averaged
    sigma_z lattice / map - 1 within a^2/2 = 0.32 % +- 2 seed sigma, sigma_delta within 0 +- 2 seed sigma.
  - Check 1 result (laptop, 200000 particles, seed 1, tmci scenario, 20 GeV; scratchpad
    `step7/b7f/check1.py`): PASS. W matrix: lattice alpha_s -0.0801 (a 0.0795, +0.75 %), map -0.0003;
    beta gamma - alpha^2 - 1 below 1e-12. Generated bunch: lattice alpha -0.0773 (-2.7 %, 1.3 sampling
    sigma from W), map +0.0026; gemitt lattice / map - 1 = +2.3e-4 (limit 4.5e-3). Also: matched beta at
    the lattice start 3.9454 m = beta* (1 + a^2) with beta* 3.9210 m at the map exit (3.946 derived);
    gamma_s equal (0.25508 / 0.25504). Map run on the single-map code (before B).
  - Check 2 on hold (2026-11-27): it tests the matched bunch only, with map and lattice starting at
    different points. Replaced by the ladder below.
- Same reference point and fast debugging lattice (user, 2026-11-27: "same behaviour with the same
  input, seed and bunch between lattice and map, first at fixed energy, matched and unmatched, then with
  the ramp"; a faster lattice for debugging before the booster; order B then A, go):
  - Cause: the map starts at the kick point transversely (min Hx, alfx -2.64) and at the synchrotron
    waist longitudinally (LineSegmentMap: half slip, RF, half slip); the lattice starts at ip_1. An
    unmatched (upright) bunch is a different mismatch on each origin.
  - B, fix: the map is always segmented from the lattice start, cut at the kick point and around the
    cavity (FCC: one Cavity element, `ac800_5`, index 33667), so the RF kick, the IBS kick and the
    observation point sit where they sit on the lattice. User cuts (`--map_cuts`) are added to these.
    The ramp follows the cycle on every segment (energy loss, damping, noise by share; RF on the RF
    segment); the IBS kick goes between the segments at the kick point; the map_cuts guard against ramp
    and IBS goes. alpha_p of the map from the 6d twiss of the lattice (was the table ALPHA_P). Changes
    every map run: flagged in KNOWN_ISSUES 23 and the summaries.
  - A, toy ring: `_inputs/make_toy_ring.py` builds an xtrack ring (FODO arcs with bends, one cavity,
    two sextupole families) and writes its lattice JSON and a parameter table JSON with the keys of
    `Booster_parameter_table.json` (mode 'toy'), every value from its own 6d twiss and radiation.
    New flags `--optics_file`, `--param_file` (default the booster files). Targets, dimensionless, from
    the booster at injection: Qs 0.034; lattice start 0.125 C after the cavity (a = 2 pi Qs d / C =
    0.080); sigma_z / lambda_RF 0.011; U0 / V as the booster; fractional tunes 0.22 / 0.29. Chosen for
    speed: longitudinal damping time 200 to 500 turns. A debugging tool: never decides a physics verdict.
  - B smoke (laptop, booster, map, 4 turns, 2000 particles): fixed energy with IBS and wake, and the
    hold4s ramp with wake, both run, 2000 of 2000. Segments: start to kick point (78304.7 m, share 0.875),
    kick point to cavity (999.5 m, share 0), cavity alone (RF), cavity to end (11340.6 m, share 0.125).
    Map fractional tunes equal the lattice. Open: the segment Q' sum to the lattice 1.989 / 1.985, the 4d
    twiss of the assembled map gives 2.053 / 2.084; to measure on the toy (tracked chromatic tune).
  - A built (`_inputs/make_toy_ring.py`, laptop): C 2894 m, rho 315.2 m, h 3861 (399.97 MHz), V 149.7 MV,
    U0 45.0 MeV, sin phi_s 0.3004, Qs 0.03386, slip fraction cavity to start 0.1250 (booster 0.1251),
    Q 66.216 / 66.286, Q' 1.95 / 1.93, alpha_p 2.603e-4; amplitude damping 1091 turns (x), 407 (s);
    equilibrium gemitt x 2.55e-8 m, sigma_delta 9.2e-4. Sliced: 20882 elements (booster about 180000).
    Differences from the booster, stated: matched beta_s at the start 3.55 m against sigma_z / sigma_delta
    = 4.0 m of the table bunch (booster 3.95 m), so the unmatched bunch is also mismatched in beta by
    13 %; injected emittance 50 times below the toy equilibrium (booster 22 times above). Hitting beta_s
    4.0 m too needs alpha_p 13 % higher, which the achromat cell counts (multiples of 32) do not give.
  - Toy smoke found three map/lattice differences, each fixed (exploratory, generation only, laptop,
    200000 particles, matched bunch; scratchpad `step7/toygen*`):
    1. Matched lattice bunch centred on the closed orbit without radiation: zeta -1.22 mm on the
       booster (check 1 dump; the xpart path gave -7e-6 m, E9), about 3.6 cm on the toy. A regression of
       the W-matrix generation, missed by check 1 (no centroid criterion). Fix: lattice closed orbit and
       W from the 6d twiss with mean radiation of `_set_line_param`.
    2. Slip spread with the length on the map: the toy straights have no slip, so the cavity-to-start
       segment had 0.157 of it against 0.125. Fix: `slippage_length` per segment from d zeta / d delta of
       the 4d twiss (`segment_chromaticity`). Map alpha_s -0.0732 -> -0.0801 (lattice -0.0800).
    3. Energy loss lumped at the segment end: closed-orbit delta of the map lower by about share / 2 U0 / E
       (toy 1.7e-4 against 8.4e-4; on the booster the -36 um of KNOWN_ISSUES 20). Fix: loss after half
       the segment slip (a longitudinal-only map element before each segment). Map delta 8.39e-4, lattice
       8.36e-4.
    After the fixes, map / lattice at the start: alpha_s -0.0801 / -0.0800, beta_s 3.5508 / 3.5506 m,
    gamma_s 0.28343 / 0.28345, gemitt 4.528 / 4.519e-6 (sampling 0.3 %), zeta -86 / -42 um (open).
    Also: the table check compared 6d radiating tunes with the 4d tunes `_match_tunes` matches; toy
    sawtooth shifts them by 4e-3. Check now on the 4d tunes.
  - Toy pilot (CRIANN 3407686, `e6066f8`, lattice, unmatched, 200 turns, 20000 particles, 4 x 28;
    worktree `xsuite_heb.v23-step7`, B7e keeps `dfb520c`): 8 min 27 s with setup. sigma_y grew 13 times
    and emit_x passed the equilibrium in 200 turns. Laptop test (1000 particles, 300 turns): stable and
    damping with mean radiation; with quantum radiation emit_y 5.1e-11 -> 1.1e-8 m and 19 lost. The
    radiating tunes 66.212 / 66.287 put 2 Qx + 2 Qy on 265 (sextupoles, 4th order), reached once
    quantum excitation enlarges x. The booster fractional tunes (target of the design) were the cause.
    Change of a toy target before any rung 1 run: fractional tunes 0.12 / 0.27 (lines to 4th order and
    Qy - Qx = 2 Qs avoided). Rebuild and repeat the laptop test before a new pilot.
  - Rebuild at 0.12 / 0.27: Jx -0.27 (antidamped), equilibrium emittance negative. Cause: the fast
    damping needs U0 / E 2.3e-3 per turn; the sawtooth (closed-orbit delta +-1.13e-3) gives a radiating
    orbit of +-2.6 mm (1.5 mm in the straight quads), and the orbit in the quadrupoles shifts the damping
    partition with the working point (0.82 at the old tunes). Booster: U0 / E 35 times smaller.
    Tapered (xtrack compensate_radiation_energy_loss): orbit 3e-12 m, partition 1 / 1 / 2, tau_x 891,
    tau_s 445 turns, delta sawtooth kept (+-1.1e-3). User choice 2026-11-28: taper the toy. `TAPER` key in
    the toy table; the code tapers the sliced lattice after tune and Q' matching when it is set (booster
    path unchanged); table check on the radiating tunes when tapered. Limits: the map applies the
    chromaticity to the full delta, sawtooth included (tune error about Q' <delta_co>); for rung 2 the
    taper must follow the ramp energy (E^4), to build then.
  - Tapered toy, laptop (1000 particles, 1000 turns, quantum): y and delta damp, but 123 of 1000 lost,
    emit_x overshoots the equilibrium. Dynamic aperture below 2 sigma_x (equilibrium) with and without
    sextupoles (natural Q' -222 / -204; particles at delta +-2e-3 lost at 1 sigma). At 450 turns of
    damping the toy is an extreme ring. User choice 2026-11-28: both, the booster at 45.6 GeV fixed now
    (rung F below) and a slower toy redesigned on the laptop in parallel. Tapering code not committed.
  - Rung F, booster at the extraction energy, fixed (design written before any run):
    - Code: `--energy_point extraction` (`ENERGY_POINT`): table JSON values ENERGY, RF_VOLTAGE,
      BUNCH_LENGTH, ENERGY_SPREAD, QS, DAMPING_TIME_*, RF_ENERGY_ACCEPTANCE at EXTRACTION; transverse
      start at EQ_EMITTANCE_*_EXTRACTION x gamma (table NORM_EMITTANCE_*_EXTRACTION are not normalised
      emittances, KNOWN_ISSUES 21). Refused with a ramp.
    - Runs: CRIANN, `submit_tmci.sh` from the step-7 worktree, 45.6 GeV, WAKE=0, IBS=0, DAMPER=0,
      CHROMA=1, SR with quantum excitation, 20000 particles, 4000 turns (3.1 tau_s, tau_s 1286 turns
      from the table 0.389 s), seeds 1 to 3, bunch matched and unmatched, lattice and map: 12 jobs.
      Lattice 4 x 28, 9 h (5.1 s/turn, B7b and B7e); map 1 x 4, 1 h 30.
    - Expectation: map and lattice start, kick and observe at the same point with the same bunch, so the
      ratios have no observation-point term: expected lattice / map - 1 = 0 for every quantity.
    - Criteria (per turn and over the last 1000 turns): |sigma_z lattice / map - 1| and
      |sigma_delta lattice / map - 1| within 2 sqrt(var_lat / 3 + var_map / 3) of 0; mean_z and
      corr(z, delta) (phase-space samples, first 200 turns) equal within the same band; unmatched: breathing
      amplitude and phase over the first 200 turns equal within the band; last 1000 turns sigma_delta and
      emit_x within the band of the table equilibrium (3.761e-4, 1.192e-10 m) on both origins.
    - Smoke (laptop, 4 turns, both origins): RF 60.98 MV, lag 144.45 deg, table check passes, map in
      four segments (the 45.6 GeV kick point lies 21.6 km before the cavity), 2000 of 2000.
    - Submitted 2026-11-28 from the step-7 worktree at `4597c09` (B7e keeps `dfb520c`): CRIANN
      3408615 to 3408626, pairs lattice / map; matched seeds 1 to 3: 3408615 to 3408620; unmatched:
      3408621 to 3408626.
    - Result (2026-11-28, scratchpad `step7/rungF_fig.py`, `rungF_eneloss.py`): FAIL as written on two
      criteria. Pass: last 1000 turns sigma_z -0.26 / -0.13 % (matched / unmatched, band 0.34 / 0.37 %),
      sigma_delta -0.29 / -0.16 % (band 0.34 / 0.37 %); corr(z, delta) -0.0002 / -0.0001 (band 0.0006 /
      0.0007); unmatched breathing amplitude +0.0001 (band 0.004), phase -0.17 rad (band 0.36); equilibrium
      sigma_delta and emit_x within +0.01 to +0.3 % of the table on both origins; no particle lost.
      Unmatched Qs dipole (kept apart): 1.95 to 1.99 mm on both origins against beta_s delta_co 2.00 mm
      (fit with the damping tau_s 1286 turns), lattice - map +2 um (band 30).
    - Fail 1, per turn: sigma_z and sigma_delta gaps outside the band on 15 to 18 % of turns. With 3 seeds
      per origin the null rate is 11.6 % (Monte Carlo; t(4)), and the gap is correlated over hundreds of
      turns: not separated from noise. Hypothesis: the origins draw different quantum-noise streams for
      the same seed (matched and unmatched gaps follow the same path). Discriminator: quantum off, or a
      shared noise stream.
    - Fail 2, mean_z: lattice - map +19.9 / +20.5 um (band 1.6 / 2.2), stationary over 4000 turns, all
      six pairs; mean delta equal within 4e-7. Lattice +8.27 +- 0.50 um, map -10.95 +- 0.48 um. H1 (lattice
      lag from the table U0, map lag from the twiss loss) out: twiss eneloss_turn 35454018.7 eV against
      the table 35452740.9 (+3.6e-5), shift 1.5 um. Both origins use a sinusoidal RF (map nonlinear mode):
      the bunch centroid moves by lambda / 2 pi (asin(sin phi_s exp(sigma_phi^2 / 2)) - phi_s) = 39.0 /
      39.1 um. Implied point-particle closed orbit: lattice -30.7 um (twiss -34.06 um, 3.3 um left), map
      -50.1 um. The offset sits in the closed orbit of the map: consistent with H2, the residual of the
      lumped energy loss after half the segment slip (KNOWN_ISSUES 20: -36 um before that fix). Direct
      test: map single particle, mean radiation, closed orbit at the start against -34.06 um.
    - Map closed orbit (laptop, 2026-11-28, user go; scratchpad `step7/mapco_fig.py`): run code, map,
      45.6 GeV, `--gaussian_noise 0`, matched, seed 1, 1000 particles, 15000 turns (11.7 tau_s; sigma_z
      2.65 mm to 22 nm, none lost). Mean zeta over the last 1000 turns -51.133 +- 0.001 um; lattice 6d
      twiss -34.06 um: lattice - map +17.1 um, inside the 16 to 20 um written before the run. The mean_z
      offset of rung F is in the closed orbit of the map. H2 supported, its mechanism not yet shown.
    - Same seed, different bunch (found preparing the quantum-off rerun): turn-0 sigma_z lattice / map - 1
      is +0.74, +0.04, -1.58 % for seeds 1 to 3 (equal matched and unmatched), per-particle correlation
      about 0.01: two independent draws (spread sqrt(2 / 2N) = 0.71 %). Cause (trace of numpy's global
      generator, laptop, both origins, 1 turn): xtrack draws from it before `_set_bunch`, 6 to 7 calls at
      tracker build (`internal_record.py:100`) and, on the map only, 86 calls at the map twiss (particle
      RNG seeds, `particles.py:1423`). The quantum-on criteria use the seed spread and stay valid; a
      quantum-off rerun would keep a constant sampling gap (linear damping keeps the ratio of two samples)
      and could not separate the hypotheses. Rerun held.
    - Fix (user go 2026-11-28, not committed): `_set_bunch` draws the bunch normals from its own generator,
      `default_rng([seed, 0, 2])` (IBS uses `[seed, rank, 1]`). Changes results: the initial bunch of a
      seed differs from runs before this fix. Check (laptop, seed 1, 2000 particles, 1 turn, both origins,
      quantum off): unmatched sigma_z and sigma_delta lattice / map - 1 = 0 exactly, matched -1.8e-7 /
      +1.2e-7 (W matrix and closed orbit of each origin); per-particle correlation 1.000000 in x, px, y,
      zeta, delta for both bunches.
  - Rung F-q0, quantum excitation off, same bunch (design written before any run):
    - Questions: is the rung F per-turn excess the different quantum-noise streams of the origins, or a
      model difference? Do both closed orbits hold when tracked?
    - Runs: as rung F with `GAUSSIAN_NOISE=0` (`submit_ramp_window_bench.sh ext_f_q0`, `submit_tmci.sh`
      passes it), code with the same-bunch fix: 12 jobs, CRIANN, step-7 worktree.
    - Expectation (derived): same initial bunch per seed, no noise, so the paired gap g_s(t) =
      X_lat,s / X_map,s - 1 (X = sigma_z, sigma_delta) is a model difference only. Quantum-on baseline
      (rung F, paired, scratchpad `step7/rungF_paired.py`): rms over turns of the 3-seed mean 0.37 to
      0.46 %, seed scatter 0.49 to 0.52 %.
    - Reading: noise streams supported if the 3-seed mean of g stays below the quantum-on rms on every
      turn, matched and unmatched. Model difference if it reaches that level with the same sign in all
      seeds. Anything between is reported as is.
    - mean_z, last 1000 turns (sigma_z damped by e^-2.3 to e^-3.1, curvature shift below 0.4 um,
      derived): map against -51.13 um (laptop tracking), lattice against -34.06 um (twiss) and -30.7 um
      (rung F implied); the lattice value decides the 3.3 um left open.
    - No equilibrium criterion (no quantum excitation). Lattice 4 x 28, 9 h; map 1 x 4, 1 h 30.
    - Result (CRIANN 3409295 to 3409306 completed, lattice 4 h 27 to 4 h 42, map 11 min; scratchpad
      `step7/rungFq0_fig.py`, board v12): turn-0 gaps 0 (unmatched), 2e-7 (matched). The 3-seed mean
      gap stays below the quantum-on rms on every turn in all four cases (max 0.20 % matched, 0.40 %
      unmatched at a breathing peak, against 0.37 to 0.45 %): noise streams supported, as written.
      Seed scatter 0.015 %. A deterministic remainder: the gap grows linearly to 0.11 % at turn 4000,
      same in sigma_z and sigma_delta, both bunches, all seeds; fitted amplitude damping 1286.2 (lattice)
      against 1285.7 turns (map), 3.7e-4; at equilibrium about 0.02 % in sigma. Cause not examined.
      mean_z matched, last 1000 turns: lattice -33.72 +- 0.01 um (twiss -34.06, +0.34; rung F implied
      -30.7: the 3.3 um sits in the quantum-on run), map -50.91 (laptop -51.13), lattice - map +17.19
      um. Unmatched keeps a +-100 um Qs dipole at turn 4000: its means are not clean orbits (offset
      +17.32 um).
  - Toy v2 (laptop, not committed): 5 GeV (the toy energy is free; U0 / E ~ E^3 / rho), 400 MHz,
    sin phi_s 0.1, 64 arc cells, tapered. C 544 m, rho 36.5 m, Q 18.12 / 18.27, Q' 1.5 / 1.8, 5906 sliced
    elements, partition 0.99 / 1 / 2.01, tau_x 6658, tau_s 3290 turns, delta sawtooth +-1.7e-4. Dynamic
    aperture 3 to 5 sigma (also at delta +-3e-3); 1000 particles, 3000 turns, quantum: none lost. 137 ms
    per turn for 1000 particles on the laptop. Open: damping slower than the 1500-turn target, and
    beta_s at the start 8.4 m against sigma_z / sigma_delta 4.0 m of the linac bunch (alpha_p C 1.79 m,
    0.86 m needed): more arc cells and a larger sin phi_s, each moving the aperture.
  - Toy improvement loop (user, 2026-11-28: analyse the issues, list the options, three agents vote on
    the direction, continue until a stable version). Each iteration: build, evaluate with
    scratchpad `step7/toy/toy_eval.py` (laptop), analyse, options, vote, change. Stable version, all of
    (written before the loop):
    T1 damping partition (tapered) Jx in [0.9, 1.1], Js in [1.9, 2.1];
    T2 tau_s in [300, 2000] turns and tau_x at most 2.5 tau_s;
    T3 Qs within 2 % of the booster 0.0338; slip fraction cavity -> start within 0.005 of the booster;
    T4 beta_s at the start within 10 % of sigma_z / sigma_delta of the linac bunch (4.0 m);
    T5 dynamic aperture, 1000 turns, mean radiation: at least 6 sigma (equilibrium) in x and in y at
       delta = delta_co and at delta_co +- 3 sigma_delta (equilibrium);
    T6 1000 particles from the linac bunch (unmatched), quantum radiation, 5 tau_s turns: none lost,
       emit_x and sigma_delta within 15 % of the equilibrium over the last tau_s if 5 tau_x fit in the run;
    T7 at most 10000 sliced elements.
  - Loop iteration 1 (v3: 96 arc cells, 5 GeV, sin phi_s 0.1): C 418 m, rho 13.45 m, Q 26.10 / 26.26,
    natural Q' -94 / -82, tau_x 2452, tau_s 1212 (T2 pass), beta_s at start 3.10 m (T4 fail), ~6000
    elements (T7 pass). Dynamic aperture about 2 mm, 2 sigma (T5 fail): with the sextupoles on, a particle
    at 8 mm blows up in x within one turn at delta 0; sextupoles off and longitudinal frozen, 30 mm
    survives. Earlier aperture tests built particles with xt.Particles and started off the closed orbit
    (no-radiation closed orbit at zeta -12 mm): their numbers are withdrawn. Options O1 (phase advance
    135 deg), O2 (sextupole scheme), O3 (higher energy, more cells), O4 (relax T2), O5 (no sextupoles);
    vote by three agents (lattice design, debugging purpose, xsuite numerics).
  - Vote 1: O2 unanimous (designer, pragmatist, numerics). The straights already had no sextupoles and the
    equal sextupoles of the 90-degree arcs were already -I pairs; the lever kept: longer arc cells
    (dispersion up, sextupoles down), straights 4 cells. Builder solves the cell drift for beta_s 4.0 m;
    tune target the nearest tune with the wanted fraction (the first v4 build pushed the straights to
    beta 241 m and failed). Q' +2 kept (2 votes of 3). Evaluation gains a doubled-slicing aperture.
  - Loop iteration 2 (v4): drift 0.497 m, rho 17.4 m, C 471 m, Q 25.12 / 25.27, Q' 1.9, emittance
    4.2e-8 m, tau_x 3171, tau_s 1567, beta_s 4.010 m, 7794 elements. T1, T2, T3, T4, T6 (0 lost in 7835
    turns, emit_x 0.98, sigma_delta 1.00 of equilibrium), T7 pass; T5 fail: 5 sigma at delta_co, 4 sigma at
    +-3 sigma_delta, 6 sigma with doubled slicing. Options A (120 deg cells), B (four sextupole families
    for aperture), C (Q' 0), D (relax T5, a criterion change after results); vote 2.
  - Vote 2: B (four families) unanimous; two of three asked first for E, the aperture against slicing.
    Aperture metric made strict (largest amplitude with all smaller ones alive, 0.5 sigma grid): the
    earlier 5 / 6 sigma were the largest survivor. E result (v4): production 3.5 / 4.0 / 4.0 sigma (delta_co,
    +-3 sigma_delta), each type doubled 3.5 to 4.5, all x2 4.5 / 4.5 / 4.0, all x4 4.5 / 4.0 / 4.0: converged
    at about 4 to 4.5 sigma. Sextupoles off: 7 sigma on momentum, 0 off momentum. B infeasible: no solution
    for Q' 2 and Q'' 0 with four families (alternate cells of a periodic FODO see the same optics).
    Options F (128 arc cells), E (gradient bends, Jx to 2), C (Q' 0), D (relax T5), H (sextupole
    placement); vote 3.
  - Vote 3: designer H (non-interleaved -I sextupoles in cells 4k+1, 4k+3) after a diagnostic (tune move to
    Qy about 0.20); pragmatist F + C; numerics working-point scan + C (F breaks T7). Taken: the cheap,
    layout-free step two voters asked for: scan of the fractional tunes (Qx 0.12, 0.16, 0.20, 0.225; Qy
    0.20, 0.27) at Q' +2 and 0 on the v4 geometry (scratchpad `step7/toy/wp_scan.py`). If no point
    reaches 6 sigma, the limit is the sextupole strength: H or F next.
  - Loop iteration 4 (working-point scan, v4 geometry; min aperture over delta_co, +-3 sigma_delta): best
    4.5 sigma at Qx / Qy frac 0.16 / 0.20 with Q' 0 (5.0 / 5.5 / 4.5); most points 3.5 to 4.5; 0.225 / 0.27
    2 to 2.5; Q' 0 about +0.5 sigma over +2; k2 about +24 / -42 m^-3 throughout. No point reaches 6 sigma:
    the limit is the sextupole strength. Vote 4: H (non-interleaved -I pairs) against F (128 cells).
  - Vote 4: H unanimous (numerics, pragmatist; designer asks for the full 8-cell version, SF pairs 8k+1 /
    8k+3, SD pairs 8k+5 / 8k+7, which needs arcs in multiples of 8: N 128 for the slip fraction).
    Loop iteration 5 (v5: sextupoles in cells 4j+1, 4j+3 only, Qx / Qy frac 0.16 / 0.20): k2 +39 to 41 /
    -83 to -87, Q'' -7300 to -8100 (x), -5000 to -5400 (y); aperture 3.0 sigma on momentum, 0 to 2 off.
    Worse than v4. Builder back to interleaved; files back to v4. Best so far: v4 at 0.16 / 0.20, Q' 0,
    min 4.5 sigma.
  - Vote 5, three-way split: designer F8 (128 arc cells, non-interleaved SF 8k+1 / 8k+3, SD 8k+5 /
    8k+7, Qx / Qy 0.16 / 0.20, Q' 0; T7 by coarser slicing); numerics G (3 GeV, same builder: sigma x0.6
    expected, aperture about 7.5 sigma; 3.5 GeV if sigma_delta eq > 1.2e-3); pragmatist D' (direct test,
    20000 particles, 5 tau_s, no loss and max amplitude below 4 sigma: a criterion change after results).
    Numerics estimates about 40 losses in production at a 4.5 sigma aperture, against D'.
  - G tested (scratchpad `step7/toy/make_toy_G*.py`, `wp_scan.py` with LATTICE, `fig_vote5.py`): the
    builder keeps tau_s, Qs and beta_s, so rho goes as E^3 (17.4 / 5.97 / 3.76 m at 5 / 3.5 / 3 GeV).
    sigma_delta eq 1.024e-3 / 1.218e-3 / 1.311e-3 (E^-1/2 gives 1.322e-3 at 3 GeV): above 1.2e-3 at
    3.5 GeV too. Emittance eq 4.20e-8 / 5.86e-8 / 6.84e-8 m: up, not down (premise of G refuted). Strict
    aperture at 0.16 / 0.20 (delta_co, +3, -3 sigma_delta): 3 GeV Q' 0 4.0 / 5.0 / 3.5, Q' 2 3.5 / 4.0 /
    3.5; v4 repeated with the same script 5.0 / 5.5 / 4.5 and 5.0 / 4.5 / 4.0 (iteration 4 reproduced).
    G is worse than v4 by about 1 sigma: dropped. Open for the user: F8 (H, the same sextupole density,
    gave Q'' -8000) or D' (criterion change), or T5 itself.
  - User choice 2026-11-28: D'. Criteria as voted, checked before any run (derived, laptop numpy):
    "max amplitude below 4 sigma" fails by statistics alone: 20000 particles at the equilibrium
    (Rayleigh amplitude in x) give P(max < 4 sigma) = 1.2e-3 on a single turn, median max 4.54 sigma;
    after 5 tau_s the beam is at about 0.99 of the equilibrium emittance (v4: tau_x 3171, emittance
    damping 1585 turns, 7835 turns). "No loss": quantum lifetime tau_x / 2 e^xi / xi, xi = A^2 / 2
    [Sands, SLAC-R-121, confirmed on INSPIRE 2026-12-15 (References); the formula not checked against the text] gives 40 losses at a 4.5 sigma aperture
    (v4 minimum, off momentum) and 5 at 5 sigma (on momentum) over 7835 turns. D' as written is expected
    to fail on both. Run held for the user.
  - Lifetime estimate checked (scratchpad `step7/toy/qlife_check.py`): a turn-by-turn model (rotation,
    damping, noise, |x| > A lost) gives lifetimes 2.6 to 3 times the formula at tau 100 turns and longer
    still at tau 20: not converged in the step, moving toward the formula as tau grows (toy tau_x 3171).
    The formula stays the upper estimate of the losses; the model says fewer is possible. Labelled.
  - D' run (user choice 2026-11-28, "loss vs prediction"; written before the run): scratchpad
    `step7/toy/dprime.py`, laptop, v4 (`_inputs/toy_ring.json` at 235c3f5) rematched to Qx / Qy frac
    0.16 / 0.20 and Q' 0 (as `wp_scan.py`), production slicing, tapered, quantum; the T6 linac bunch
    (table injection emittances, sigma_z 4 mm, sigma_delta 1e-3), 20000 particles in 8 independent parts
    of 2500 (`default_rng([1, k])`, no interaction), 5 tau_s = 7835 turns. Records the loss turns and
    delta, and every 100 turns the x and y amplitudes of the survivors in sigma of the equilibrium.
    Pass: losses at most 40 (formula at 4.5 sigma, the v4 minimum; labelled, the user's criterion).
    Reported with it: final x amplitude distribution against Rayleigh (equilibrium), max amplitude per
    100 turns, loss turns against the approach to equilibrium. Smoke (200 particles): none lost, max
    3.9 sigma, tau_x 3171, tau_s 1567 turns.
  - D' result (2026-11-29, 8 parts, 1.25 s/turn each, figure `toy_dprime.png` on the Evidence Board
    v11): 0 of 20000 lost over 7835 turns. Pass as written (limit 40). Final x amplitudes on the
    Rayleigh curve of the equilibrium emittance down to 1e-4 (median 1.173 against 1.177). Largest
    amplitude per 100 turns follows sqrt(2 ln N) of the growing emittance and reaches 5.2 sigma once
    (turn about 5800) without a loss. Formula odds of 0 lost: 4e-18 at 4.5 sigma, 0.7 % at 5 sigma;
    with the turn-by-turn model's 2.6 to 3 times longer lifetime, 15 to 19 % at 5 sigma. The zero fits
    an aperture above the scan's 4.5 sigma or a longer lifetime than the formula; not separated.
    Proposed: v4 at 0.16 / 0.20, Q' 0 as the rung 1 lattice (no losses in the way of the origin
    comparison). User approved 2026-11-29: v4 at 0.16 / 0.20, Q' 0 is the rung 1 lattice.
  - Rung 1 spec (user, 2026-11-29): 5 tau_x = 15856 turns (transverse equilibrium too), 20000
    particles, quantum on, seeds 1 to 5, matched and unmatched, lattice and map (20 jobs). Toy files
    rebuilt by `make_toy_ring.py` with DQ 0 (Q_FRAC 0.16 / 0.20 already): every knob equals the D'
    rematch of the 235c3f5 file within 6e-7 (match tolerance); sliced tunes 25.1554 / 25.1953, Q'
    -0.14 / -0.10, tau_x 3171, tau_s 1567 turns. Run code smoke (laptop, 1000 particles, 50 turns,
    both origins): table check within 1e-4, completed, none lost. CRIANN pilot (lattice 200 turns,
    map 1000 turns, test queue) sets TOY_TIME and TOY_MAP_TIME before toy_r1.
  - Pilot (CRIANN 3409982 / 3409983 at 324668b): completed, none lost, table check within 1e-4;
    setup about 7 min, lattice about 0.22 s/turn on 4 x 28, map 0.015 to 0.035 s/turn on 1 x 4.
    Rung 1 submitted with TOY_TIME 02:30:00, TOY_MAP_TIME 01:00:00 (1.5 times or more):
    CRIANN 3409987 to 3410006 (lattice / map alternating, matched seeds 1 to 5, then unmatched).
  - Rung 1 result (all 20 completed, lattice 1 h 05 to 1 h 13, map 11 min; scratchpad
    `step7/rung1_fig.py`, board v13): fail as written on two criteria, as rung F. Per turn 18 to 23 %
    of turns outside the band (null 8.1 % with 5 seeds per origin, t(8)); matched and unmatched follow
    the same path, down to -1 % near turn 10500. mean_z lattice - map +35.6 um, band 1.5, stationary.
    Pass: last 1000 turns (sigma_z -0.23 / -0.14 %, sigma_delta -0.26 / -0.17 %, bands 0.30 / 0.42 %),
    tilt, unmatched breathing amplitude and phase, Qs dipole, equilibrium sigma_delta and emit_x on
    both origins. No particle lost.
  - User go 2026-11-29 for three follow-ups (designs written before any run):
    - R1-q0, toy quantum off, same bunch (as rung F-q0): `submit_ramp_window_bench.sh toy_r1_q0`, seeds
      1 to 3, matched and unmatched, both origins, 15856 turns, 12 jobs, CRIANN, same wall times.
      Reading: noise streams supported on the toy if the 3-seed mean paired gap stays below the rung 1
      quantum-on rms (seeds 1 to 3: sigma_z 0.49 / 0.55 %, sigma_delta 0.50 / 0.56 %, matched /
      unmatched) on every turn; model difference if it reaches it with the same sign in all seeds. Fitted
      amplitude damping times per origin (second half). mean_z matched, last 1000 turns: tracked closed
      orbit per origin; lattice against its 6d twiss set up as the run code.
    - M-cuts, map closed orbit against segmentation (laptop, map only, quantum off, matched, seed 1,
      1000 particles, 8000 turns = 5.1 tau_s): `--map_cuts` adds N - 1 cuts at s = k C / N (N 1, 2, 4,
      8, 16) to the default ones (start, kick point, cavity alone). Each segment carries its share of
      U0 as one kick. H2 (lumped loss): the map orbit moves with N toward the lattice tracked orbit
      (R1-q0), the error falling about as 1 / N (scaling argument: per segment the lumped error goes as
      the segment length squared; not derived further). Out if the orbit does not move with N (change
      below 1 um from N 1 to 16). Anything else reported as is.
    - New per-turn criterion (a change after results, rung 1 and rung F both failed the per-turn test
      with quantum on; this is a new analysis): judged on the quantum-off paired runs, where the two
      origins share the bunch and have no noise. (a) Damping: |tau_lat / tau_map - 1| / 2, the shift
      of the equilibrium sigma, below the quantum-on last-1000 band (rung 1: 0.30 / 0.42 %, rung F:
      0.34 / 0.37 %). (b) Rest: the 3-seed mean paired gap minus the fitted damping term
      t (1 / tau_map - 1 / tau_lat) within the quantum-on per-turn band of the same rung on every turn,
      sigma_z and sigma_delta, matched and unmatched. Applied to rung F-q0 and R1-q0. The quantum-on
      per-turn criterion stays reported as written (fail).
  - New criterion on rung F-q0 (scratchpad `step7/crit3.py`, board v14): (a) pass, equilibrium shift
    0.018 % against band 0.34 / 0.37 %. (b) matched pass (rest at most 0.09 %); unmatched fail, 33
    (sigma_z) and 23 (sigma_delta) turns outside, where the band drops to 0.05 %. Cause measured: map Qs
    above the lattice by 5 to 7e-6 (breathing f / 2 lattice 0.0196787, map 0.0196837, unmatched; table
    0.0196698), relative 2.5 to 3.6e-4; the breathing dephasing A 2 pi 2 dQs t predicts 0.30 %, observed
    0.29 %.
  - R1-q0 result (all 12 completed, lattice 57 min, map 10 min; scratchpad `step7/r1q0_mcuts_fig.py`,
    `qs_fit.py`, `crit3.py`, board v14). As written: model difference, not noise streams. The 3-seed
    mean gap reaches 0.76 % (matched) and 6.7 % (unmatched), above the quantum-on rms 0.49 / 0.55 %, same
    sign in all seeds on 96 to 98 % of turns. Two terms, both measured: map Qs above the lattice by
    8.4e-6 (breathing f / 2 lattice 0.0338617 to 0.0338622, map 0.0338702 to 0.0338706, all 12 runs;
    table 0.0338621), relative 2.5e-4 as on the booster; and map damping time 1566.3 against 1567.1
    turns (5e-4). |t (1 / tau_map - 1 / tau_lat)| + 2 A sin(2 pi dQs t) with the fitted A (0.0023 /
    0.041) gives 0.84 / 6.6 % at the end, observed 0.76 / 6.7 %. New criterion: (a) pass (0.025 %
    against 0.30 / 0.42 %); (b) matched fail by 2 to 3 turns (rest 0.28 %), unmatched fail on 12300
    turns (the dephasing). mean_z, last 1000 turns: lattice -0.03 um, map -35.56 um, seed spread below
    0.01 um. Lattice 6d twiss set up as the run code, tapered: -0.03 um (equal to tracking); untapered
    -29.14 um. Cavity lag_taper +2.5e-5 deg (0.05 um): the taper moves the orbit through the magnets
    (scaled to the local energy), not the RF phase.
  - M-cuts result (laptop, 5 runs completed, 1000 alive, figure as R1-q0): H2 not out (the orbit moves
    5.5 um from N 1 to 16). Map mean_z -35.560, -32.737, -31.359, -30.312, -30.104 um for N 1, 2, 4, 8,
    16; a + b / N: a -29.74 um, b -5.87 um, residual rms 0.14 um (a + b / N^2: 0.67 um). The N 1 laptop
    value equals R1-q0 on CRIANN within 0.003 um. The limit sits 0.6 um from the untapered lattice orbit
    and 29.7 um from the tapered (tracked) one. Same runs, not in the design (reported as found): map
    Qs 0.0338695 to 0.0338617 (a 0.0338613, b 8.3e-6, rms 1.2e-7; the R1-q0 dQs 8.4e-6 equals b), and
    tau_s 1566.26 to 1567.01 turns (lattice 1567.13).
  - Reading (proposal, not yet a result): on the toy the rung 1 mean_z offset +35.6 um splits into
    the taper (29.1 um; the map has no taper and its limit sits on the untapered orbit; mechanism
    proposed, not checked in the map code: the map applies the slippage to the full delta, sawtooth
    included, as written above for the chromaticity) and the lumped map (5.9 um at the default
    cuts, falling as 1 / N), 0.6 um left. The Qs and damping differences fall with N to the lattice
    values: the lumped map, not noise, sets the per-turn gaps once the noise is removed. Booster (rung
    F, untapered): the 17 um map orbit offset and dQs 2.5 to 3.6e-4 are untested against N. Sufficient
    for the toy because a + b / N fits all three quantities within their scatter; what would change it:
    a booster M-cuts that does not fall as 1 / N. Credible alternative not separated: the cuts sit at
    quadrupole entries near k C / N, not exactly at it.
  - Booster M-cuts design (user go 2026-11-29, written before the run): as the map closed orbit run
    (45.6 GeV, `--mode z --energy_point extraction`, map, quantum off, matched, seed 1, 1000 particles,
    15000 turns = 11.7 tau_s), with `--map_cuts` at the sliced element nearest k C / N, N 1, 2, 4, 8,
    16, 32, 6 laptop runs in parallel. Default segments: start, kick point (57.66 km), cavity. Instrument
    check: N 1 reproduces -51.133 um within 0.01 um. Measured per N: mean_z last 1000 turns, Qs
    (breathing f / 2, `qs_fit.py`), tau_s (log sigma_z slope, second half). References: lattice tracked
    -33.72 um, untapered 6d twiss -34.06 um (the booster is untapered); lattice Qs 0.0196787 and tau_s
    1286.18 turns (rung F-q0). Reading: the toy decomposition holds on the booster if the orbit, Qs and
    tau_s each fit a + b / N and the orbit limit a lies within 1 um of -34.06 um (toy: 0.6 um). Out if
    the orbit changes by less than 1 um from N 1 to 32. A limit away from -34.06 um means a second map
    term on the booster; reported as is.
  - Booster M-cuts result (6 runs completed, 4 to 35 segments; scratchpad `step7/mcuts_fig.py`, board
    v15). Instrument check passes: N 1 -51.1335 um. H2 not out: the orbit moves 14.5 um, -51.13, -46.99,
    -41.82, -39.75, -37.67, -36.67 um for N 1 to 32, monotone toward the lattice (2.6 um from -34.06 at
    N 32). The toy decomposition does not hold as written: a + b / N fits badly (rms 1.46 um, toy
    0.14) and its limit -37.47 um lies 3.4 um from -34.06; the orbit is still falling at N 32, past
    that limit. Qs 0.0196865 to 0.0196815 (a 0.0196818, rms 5e-7), lattice 0.0196787: 64 % of the gap
    removed at N 32. tau_s 1285.69 to 1286.12 turns (a 1286.10, rms 0.04), lattice 1286.18. All three
    move toward the lattice with N; their convergence on the booster is slower than 1 / N in the cut
    count. Not separated: the cut count is a poor measure of segmentation on a ring with long straights
    (the N 2 and 4 cuts fall at IPs), against a second map term. Discriminator proposed, not run: cuts
    by equal radiated energy (or bending angle) per segment.
  - Booster M-cuts E design (user go 2026-11-29, written before the run): as booster M-cuts, but the
    N - 1 cuts at the sliced element nearest where the cumulative radiated energy, sum of h^2 L over
    the bends (h = angle / L), reaches k / N of the total. Reading: segmentation by energy explains the
    booster if the orbit fits a + b / N with rms at most 0.3 um (toy 0.14) and its limit lies within
    1 um of -34.06 um; otherwise a second map term, reported as is. Qs and tau_s reported with the same
    fit.
  - Booster M-cuts E result (6 runs completed; board v16): same values as the length cuts within
    0.04 um (orbit -51.13, -46.99, -41.82, -39.75, -37.67, -36.63 um), a + b / N rms 1.47 um, limit
    -37.46 um. As written: second map term; cut placement is not the cause.
  - Exploratory, variable chosen after these results (scratchpad `step7/mcuts_sumL2.py`, board v16):
    x = sum L_i^2 / C^2 over the actual map segments (the default cuts make them uneven: N 1 booster
    57.7, 21.6, 11.3 km). All three quantities are linear in x on both rings (orbit rms 0.11 / 0.11 /
    0.20 um for toy, booster length, booster energy; Qs rms 2 to 7e-8; tau_s rms below 0.006 turns).
    Limits against the lattice: toy orbit -29.50 um (untapered twiss -29.14, 0.36 um), booster orbit
    -35.71 / -35.75 um (twiss -34.06, 1.65 to 1.69 um; tracked -33.72, 2.0 um); tau_s 0.03 to 0.06
    turns below the lattice on both. Qs reference like for like: the fitted Qs depends on the bunch
    (rung F-q0 matched lattice seeds 0.0196794 to 0.0196822), while the paired map - lattice gap of
    the same bunch is stable (matched 5.6 to 5.7e-6 booster, 8.4e-6 toy); reference = M-cuts N 1 minus
    that gap: booster 0.0196808, toy 0.0338611. Limits 0.0196811 / 0.0196812 and 0.0338610: within
    4e-7. Reading (proposal): the lumped map error goes as sum L_i^2, as the scaling argument says;
    the map's Qs and damping converge to the lattice; the booster orbit keeps a 1.7 to 2.0 um term
    that segmentation does not remove (toy 0.36 um), not identified. At the default cuts (x 0.48) the
    segmentation term is 15.5 um of the 17.4 um rung F map orbit offset.
  - Map correction hunt (user 2026-11-29: the map simplifies the lattice; find the origin of each
    residual and add a term, depending on the segmentation, that conserves the lattice quantities:
    closed orbit, Qs, damping). Design written before any result:
    - Instrument (fast, no tracking): the run code's own map line (setup of run_simulation, track
      replaced by a dump), closed orbit by Newton on the one-turn map, Qs and damping from the
      eigenvalues of the one-turn Jacobian (finite differences). Lattice side: 6d twiss with mean
      radiation, as the run code. Validation before use: on booster M-cuts N 1 to 32 the instrument
      reproduces the tracked map orbit within 0.1 um, Qs within 5e-7, tau_s within 0.1 turn; and the
      tracked lattice orbit (-33.72 um) and the twiss Qs, tau_s on the lattice side.
    - Hypotheses, each with its discriminating change on the instrument:
      HA, loss and slip placement in a segment: the map takes the loss after half the slip; the
      lattice loses energy where the bends are and slips where the dispersion is. Exact closed-orbit
      path length needs slip_after = integral of rho_slip(s) F(s) ds over the segment (F the
      cumulative loss fraction in the segment), from the twiss. Predicts the sum L^2 orbit term.
      HB, second-order momentum compaction: the map slips linearly in delta; the lattice slips with
      the delta_co sawtooth squared. Predicts an orbit term independent of N (candidate for the
      booster 1.7 to 2.0 um).
      HC, damping placement: the map damps delta once per segment at the exit (about zero); the
      lattice damps along the bends. Candidate for the Qs and tau_s terms.
      HC', added after reading the xtrack kernel (xtrack 0.98.12, linesegmentmap.h; before any
      instrument result on it): the map damps pzeta about zero at the segment end, while its
      constant loss per segment comes from the lattice closed orbit, delta_co-dependent part
      included: the delta-dependent loss is counted twice, -r_k delta_co,k per segment. Estimate on
      the booster: r = 2 / tau_s, |delta_co| up to U0 / 2E = 3.9e-4, 27 keV per turn, lambda / 2 pi
      dE / (V cos phi_s) = 33 um times a geometric factor below 1, and it falls with segmentation (the
      loss-weighted mean of the sawtooth goes to 0). Instrument change: damping about the lattice
      pzeta_co at each segment end (energy increment r / (1 - r) ptau_co p0c on the damping element).
    - Pass for a correction: with it, the instrument gives the lattice orbit within 0.5 um, Qs within
      5e-7 and tau_s within 0.1 turn at every N from 1 to 32, booster and toy; then one tracked
      check per ring (N 1, map, quantum off). Code change only after the user approves the term.
  - Map correction hunt, results (scratchpad `step7/maplin.py`, `maplin_table.py`):
    - Instrument validation against the tracked M-cuts, all 11 settings: orbit within 0.004 um,
      tau_s within 0.1 turn (toy N 1 0.094). Qs: booster +3e-7, toy +8 to 9e-7 at every N (outside
      the written 5e-7; constant in N, consistent with the tracked breathing at finite amplitude;
      the comparisons below are linear map against linear twiss). Lattice references, 6d twiss as
      the run code: booster -34.06 um, Qs 0.0196819, tau_s 1286.139; toy (tapered) -0.03 um,
      0.0338621, 1567.130.
    - HA out: lattice-weighted split f 0.50 +- 0.005, no change. HB out: the delta^2 path on the
      sawtooth is 0.015 um per turn, no change.
    - HC' (damping about the lattice pzeta_co of the segment): booster orbit error -17.07 to -1.54 um
      (constant in N), toy -35.54 to -29.32 um (the taper left).
    - HD (pzeta damping with the loss, after half the slip; added after HC' left Qs scaling with N):
      Qs error +50e-7 (booster N 1) and +83e-7 (toy N 1) to a constant -4.5e-7 and -3.0e-7.
    - HE (damping factor exp(-r) for 1 - r; added after HD left tau_s scaling with N): tau_s error
      -0.47 / -0.77 turns at N 1 to within 0.02 / 0.05 turns at every N.
    - HF (map RF lag from the table U0 as the lattice cavities; found as the constant left, equal to
      the 1.54 um stable-phase shift of the 1278 eV twiss - table difference): booster orbit -1.545 to
      -0.009 um.
    - HG (per segment, a constant zeta shift that gives the lattice closed-orbit zeta advance;
      covers the taper): toy orbit -29.40 to -0.05 um; booster shifts about 0.01 um.
    - With HC' + HD + HE + HF + HG at every N (booster 1 to 32, toy 1 to 16; board v17): orbit within 0.05 um, Qs -3.0 / -4.5e-7
      (constant, within 5e-7, not identified), tau_s within 0.06 turn. Pass on the instrument for the
      longitudinal plane. Not yet checked: transverse damping (same 1 - r form as HE), the
      equilibrium sizes with quantum excitation, the ramp (corrections scale with delta_co, E^3),
      and the tracked check per ring.
    - HE on x and y (exp(-r) for 1 - r): tau_x, tau_y within 0.013 turn of the twiss at every N.
    - Equilibrium (instrument: per-element Jacobians at the closed orbit, noise covariances,
      discrete Lyapunov, normal-mode emittances through the lattice W at the start; against the
      twiss kick_as_co eq_gemitt). Lattice spread kick_as_co against full: toy x 3.7e-4,
      zeta 1.3e-3; booster x 5e-4, zeta 1.6e-3. Map as built with the corrections above: booster
      within 1e-4; toy N 1 zeta +4.8e-3, toy N 8 x +0.676. Cause: diagonal px noise at a segment
      exit with dispersion feeds the x mode wrongly; pzeta noise sqrt(share) ignores where the
      lattice excites.
    - HN (amplitudes times sqrt((1 - e^-2r) / 2r)): no change on toy N 8. HN' (px, pzeta noise per
      segment from the kick_as_co summands): toy N 8 x +0.229. HN'' (per segment, covariance
      W diag(g) W^T at the exit, g the mode growth eq (1 - e^-rate) times the segment part of the
      kick_as_co summands; vertical by the loss share): x within 3.4e-4 in all four cases, zeta
      within 5.5e-4 except booster N 8 -7.3e-4 (-8.3e-4 with the old noise, so not from the noise
      form) (scratchpad `step7/maplin11`); all below the lattice method spread. No equilibrium
      tolerance was written before these results: open for the user. Production check: the
      production map reproduces these instrument values per case.
      Vertical: the map adds the table coupling source by design, no lattice reference.
    - Instrument bug found on the way: the first HN'' run hung 10 h in track_line, because the
      Jacobian reset cleared only the uncorrelated noise flag. Fixed (both flags), rerun.
    - Production (user 2026-11-29 "if ok, move to production"), utilities62, not committed:
      map_segments adds ptau_co, zeta_shift, growth_share, W_exit; _set_map: lag from the table U0
      (HF), factors exp(-rate share) (HE), pzeta damping on the loss element (HD), damping centre
      (exp(r_z) - 1) ptau_co p0c in the energy increment (HC'; dropped in the undamped twiss copy),
      ZetaShift per segment (HG), correlated noise W diag(g) W^T (HN''). Ramp: same terms;
      assumed scalings centre E^4, zeta shift E^3, noise E^2.5, to be checked by rung 2.
    - Production map on the instrument (scratchpad `step7/prodcheck.py`, `prod2/`; booster and toy,
      M-cuts 1 and 8): orbit, Qs, tau as the instrument corrections (booster 0.000 um, -4.5e-7,
      tau_s within 0.018 turn; toy -0.051 um, -3e-7, 0.034 turn); x and zeta equilibria equal to the
      instrument HN'' within 1.7e-5; vertical -3.9e-4 (booster) and -3.2e-4 (toy) from it, the
      expected -r_y / 2 of the exp(-r) noise form. First attempt passed the noise square root to the
      LineSegmentMap constructor, which takes a covariance (emittances 1e5 to 1e7 too large); fixed.
    - Regression test `tests/test_map_conservation.py` (toy, M-cuts 1 and 8, no tracking): passes.
      Emittance tolerance per plane = the lattice kick_as_co / full spread (proposal, see above).
    - Tracked check design (user go 2026-11-30, written before the runs): map side of rung F-q0,
      R1-q0, rung F and rung 1 rerun at e2d8e67 on the laptop, matched, seed 1, the rung's own
      arguments (20000 particles; booster 45.6 GeV 4000 turns, toy 15856 turns; default cuts),
      against the stored CRIANN lattice runs. Quantum off (same bunch as lattice seed 1): mean_z last
      1000 turns within 0.5 um of the lattice; breathing f / 2 within 1e-6 of the lattice (before: map
      above by 5 to 8.4e-6); paired |sigma_z, sigma_delta map / lattice - 1| below the rung's
      quantum-on rms band (rung F 0.34 %, rung 1 0.49 %) on every turn. Quantum on: last 1000 turns
      mean_z, sigma_z, sigma_delta of map seed 1 within 2 sd sqrt(1 + 1 / n) of the n lattice seeds
      (before: mean_z +35.6 um toy, +17 um booster off); per-turn gap reported, not judged (one map
      seed).
    - Tracked check result (scratchpad `step7/track_check.py`, `track1/`, `track2/`, figures there).
      Quantum off: pass on all criteria, both rings. Booster F-q0: mean_z -33.84 against -33.73 um
      (old map -50.92), breathing f / 2 0.0196801 against 0.0196799 (old 0.0196856), tau_s 1286.15
      against 1286.17 turns, largest paired gap 0.008 % (old 0.17 %). Toy R1-q0: -0.08 against
      -0.03 um (old -35.56), 0.0338617 against 0.0338618 (old 0.0338703), 1567.13 against 1567.13,
      0.009 % (old 0.67 %). Quantum on: fail as written on mean_z, both rings: map - lattice
      -2.1 um booster (limit 0.66), -1.7 um toy (limit 0.77); old map -19.8 and -36.7 um. sigma_z,
      sigma_delta: a second run of the same seed and same bunch (track2; the noise stream differed,
      cause not traced) moved the booster from +0.24 / +0.27 % (fail) to +0.07 / +0.10 % (pass) and
      the toy from +0.25 / +0.27 % to +0.23 / +0.25 % (sigma_delta fail to pass): one map seed does
      not decide the sigma criteria. mean_z stayed at -2.1 / -1.7 um in both runs: systematic,
      quantum-on only (absent with quantum off), cause open. The stored rung F lattice runs predate the
      same-bunch fix (turn 0 at -56.8 um against -11.5 um now); after 3.1 tau_s that leaves at most a
      2 um damped dipole on the booster, none on the toy (10 tau_s).
    - Follow-up design (user go 2026-11-30, written before the runs), laptop, e2d8e67, quantum on,
      matched, rung arguments as above. (1) Map seeds 2 to 3 (booster) and 2 to 5 (toy), so the map
      has the lattice seed count; criteria of rung F and rung 1 as written for the last 1000 turns:
      |lattice - map| of the seed means within 2 sqrt(var_lat / n + var_map / n), sigma_z,
      sigma_delta, mean_z. (2) Booster seed 1 with map noise in one plane set (scratch wrapper on
      noise_emit, no production flag): longitudinal only, transverse only. mean_z shift from the noise =
      quantum-on last 1000 minus the quantum-off orbit (-33.84 um). Reading: if the longitudinal-only
      shift equals the full-noise shift (+38.95 um) and the transverse-only one is below 0.3 um, the map
      has no transverse path term and the lattice's extra +2 um is a candidate for path lengthening
      with betatron amplitude (to be checked on the lattice); a longitudinal-only shift different from
      the full one points to the RF or slip treatment under noise.
    - Follow-up result (scratchpad `step7/seeds_check.py`, `track3/seeds_booster.png`,
      `seeds_toy.png`). (1) Seed means, last 1000 turns: sigma_z, sigma_delta pass on both rings
      (booster -0.03 / -0.01 %, limit 0.44 / 0.45 %; toy +0.04 / +0.06 %, limit 0.29 %; old map +0.23
      to +0.29 %). mean_z fails on both: -2.17 um booster (limit 0.46), -1.68 um toy (limit 0.39), seed
      sd 0.26 to 0.28 um. Found, not in the design: the map seed sd of the last-1000 sigma is 0.30 to
      0.39 %, 3 to 8 times the lattice's (0.05 to 0.12 %). (2) Booster noise planes: longitudinal only
      shifts mean_z by +38.99 um, the full noise by +39.00 um, transverse only by 0.00 um. As written,
      the map has no transverse path term. Magnitude check added after the result (not in the design):
      tan(phi_s) k sigma_z^2 / 2 (lag 144.45 deg, 800 MHz) gives 39.09 um for the map sigma_z and
      38.91 um for the lattice's; observed map +39.00, lattice +40.99 um. The map follows the RF
      curvature; the lattice has 2.1 um more. Path lengthening with betatron amplitude is still to be
      checked on the lattice. Other candidate: a lattice energy loss in quantum mode above the mean-mode
      one by about 1.7 keV per turn (5e-5 of U0), the size of the 1278 eV that moved the orbit by
      1.54 um under HF.
    - Lattice excess design (written before running; scratchpad `step7/excess.py`). Question: which
      one-turn mean kick of the lattice, absent from the map, moves the lattice bunch 2.08 um beyond
      the RF-curvature estimate (lattice seed se about 0.16 um, so +-0.3 um on the difference)?
      Hypotheses: Q quantum-mode mean energy loss above the mean mode; P path lengthening with
      betatron amplitude; E energy loss growing with betatron amplitude; L longitudinal
      nonlinearity of the lattice that the map lacks. Instrument: one turn from the booster lattice
      6d closed orbit (mean radiation), and from the map line (noise off), of the same particles:
      at the closed orbit (O), Gaussian in the transverse modes only (T, eq_x and the run's
      vertical noise_emit), longitudinal only (L, eq_zeta), all modes (A); W matrix of the lattice
      start. Metric: excess mean kick d = <v_out - v_in> - (same at O), in zeta and ptau, lattice
      minus map; equilibrium shift dz = [(I - M)^-1 d]_zeta with M the lattice one-turn matrix
      (mean radiation). Q: lattice quantum vs mean on O, 1e6 particles (1.7 keV is 5e-5 of U0).
      P, E: T with radiation off (path) and mean (energy). L: L case. Success: the sum of the
      A-case shift (mean radiation) and the Q shift equals 2.08 um within 0.3 um; the hypothesis
      carrying most of it is the candidate for a map term, which is then tested by tracking.
    - Lattice excess result (scratchpad `step7/excess/full/booster.json`, `excess_vs_twiss.png`;
      booster extraction, 1e5 antithetic particles, Q 1e6, one turn). Fails as written: A + Q =
      1.30 um against 2.08 +- 0.3 um; the Q term is noise-limited (-0.91 +- 1.14 um, consistent
      with zero; the 1.7 keV candidate would give about +2 um, 2.5 se away), and the tolerance did
      not include its error. Without Q (a change after the result, labelled as such): A lattice -
      map = +2.21 +- 0.35 um, within the observed 2.08 +- 0.3. Split: betatron T +1.592 +- 0.007
      um (energy loss, path P 0.000 um), longitudinal L +0.61 +- 0.35 um. Second instrument
      (`step7/ampliloss.py`, twiss only): quadrupole radiation of off-axis particles, dU / U0 =
      (eps_x S_x + eps_y S_y + sigma_delta^2 S_D) / I2 with S = sum k1^2 L (beta or D^2); 1341 eV
      and +1.61 um for the betatron part, 507 eV and +0.61 um for the dispersive part (I2 gives
      U0 = 35.47 MeV against the table 35.45). Best explanation: the lattice loses energy in the
      quadrupoles in proportion to each particle's betatron action and delta^2; the map's loss is
      a constant plus linear damping and has no such term. Not yet shown: that adding the term to
      the map closes the tracked mean_z gap (needs a map change and a tracking rerun).
    - HQ design (option 1 approved 2026-11-30, on condition that the cost stays small at large
      bunch populations). Map term: quadrupole radiation of off-axis particles, one thin compiled
      element at each segment entrance, per particle dE = -K (S_x J_x + S_y J_y + S_D (delta -
      delta_co)^2), J from the betatron part (x - D delta, px - D' delta) with the segment
      entrance optics of the map, photons along the motion (angles kept). K = C_gamma E^4 / (2 pi)
      = 2 r_c E^4 / (3 m^3) from the constants. Segment sums over thick elements, values at the
      element centre: S_x = sum L beta_x g_x, S_y = sum L beta_y g_y, S_D = sum L (g_x D_x^2 + g_y
      D_y^2), g_x = k1^2 + k1s^2 + 2 h k0 k1, g_y = k1^2 + k1s^2 (|B|^2 (1 + h x) to second order;
      the angle terms h^2 x'^2 / 2 are left out, about 1e-6 of the quadrupole term here). S_D is
      zero when the map runs without dispersion. Ramp: K as E^4, delta_co as E^3 (ramp rung 2
      checks both). Criteria, written before coding: (1) K I2 equals the twiss energy loss within
      0.1 %; (2) excess.py on the new map: T lattice - map within 2 se of zero (se 0.007 um), L and
      A within 2 se; (3) tests/test_map_conservation.py passes unchanged (orbit, Qs, tau,
      equilibria); (4) cost: map tracking time per turn at 1e6 particles, CPU, with and without the
      elements, increase below 5 %, else fall back to option 2; (5) tracked quantum-on seeds
      (booster seeds 1 to 3, toy 1 to 5, as before): mean_z within the seed-mean limit (booster
      0.46, toy 0.39 um), sigma_z and sigma_delta still within theirs.
    - HQ implemented (`_classes/quad_radiation.py`, `.h`; utilities62 map_segments, _set_map,
      _set_ramp). First version centred J on x = D delta and failed (3): the map closed orbit
      sits off it by D times the energy sawtooth, the quadratic term then has a linear part,
      tau_x -12 turns at 11 segments. The element now takes the closed orbit of lring (element
      off there) and is quadratic about it. Found in passing: test_map_conservation printed "ok"
      when its check failed (run_simulation catches the AssertionError); it now exits non-zero on
      failure, and the committed map (e2d8e67) passes under the fixed harness.
    - HQ results 1 to 4. (1) K I2 / twiss energy loss - 1: toy +3.7e-5, booster -5.1e-6. (2)
      `step7/hq/excess/booster.json`: lattice - map T +0.001 +- 0.010 um, L +0.001 +- 0.35, A
      +0.002 +- 0.35 (before HQ +1.592, +0.61, +2.21). (3) Passes, 4 and 11 segments; at 11
      segments eq_x -3.39e-4 against the tolerance 3.71e-4 (before -2.72e-4). (4)
      `step7/hq/cost/cost.json`, 1e6 particles, 10 turns, 3 alternating repeats: best time with /
      without 0.97 (0.71 / 0.73 s per turn), below the repeat spread.
    - HQ result 5 (`step7/hq/track/seeds_booster.png`, `seeds_toy.png`; map seeds as before,
      against the stored lattice seeds): passes on both rings. mean_z map - lattice: booster
      +0.04 um (limit 0.48), toy +0.11 um (limit 0.39); before HQ -2.15 and -1.74. sigma_z,
      sigma_delta: booster -0.06 / -0.04 % (limits 0.44 / 0.44 %), toy +0.03 / +0.05 % (limits
      0.30 %). Still open: the map seed sd of the last-1000 sigma, booster 0.37 / 0.38 %, toy 0.31
      %, against the lattice 0.05 to 0.12 %.
    - Seed spread, exploratory (`step7/seed_corr.py`, `hq/track/seed_corr.png`). Same particle
      count on both origins (20000). Shared quantum stream between lattice seeds rejected: sigma_z
      series of different seeds are not correlated (lattice -0.62 to 0.47, map -0.48 to 0.76, the
      same on both origins). Turn-by-turn fluctuations look alike on both origins (about 0.5 %,
      1/sqrt(2N), with a slow drift over a damping time), so a last-1000 mean holds about one
      independent sample, and 0.4 to 0.5 % is the expected seed sd. The map is at that level; the
      lattice sd is below it. F test map / lattice variance: booster F 55 (2, 2 dof), p 0.04; toy
      F 6.7 (4, 4 dof), p 0.09. Not settled with 3 and 5 seeds; more seeds per origin would.
    - Seed spread, second instrument (exploratory, `step7/seed_sd_expect.py`): sd of the last-1000
      mean predicted from each run's own series (integrated autocorrelation time, Sokal window
      5): booster lattice 0.25 %, map 0.26 %; toy lattice 0.39 %, map 0.43 %. The fluctuations
      agree between origins; the lattice seeds agree among themselves more than their own series
      predict (chi2: booster p 0.04, toy p about 0.02).
    - Seed spread design (written before running). Question: is the lattice seed sd of the
      last-1000 sigma_z, sigma_delta mean below the per-run prediction? Runs: toy, lattice, matched,
      seeds 6 to 15, CRIANN step-7 worktree at fd2f79b (lattice code identical to 324668b of seeds
      1 to 5), parameters of toy_r1; map seeds 6 to 15 at 62ae0e1 on the laptop. Metric: seed sd
      over seeds 1 to 15 per origin, against the mean per-run prediction; chi2 test with 14 dof,
      two-sided 5 %. Outcomes: both consistent with the prediction, the 5-seed values were chance,
      and the criteria limits can use the pooled spread; lattice still below at 5 %, the lattice
      seeds are not independent and the cause is searched before any limit uses them. Booster not
      rerun (7 lattice seeds would cost about 7000 core-hours).
    - Seed spread result (2026-12-01; lattice seeds 6 to 15 CRIANN 3412583 to 3412592, map seeds 6 to
      15 CRIANN 3412644 to 3412653 at 62ae0e1, not the laptop as written: laptop overloaded; inputs
      identical to seeds 1 to 5 except seed, site and kernel; `step7/seeds15.py`,
      `seeds15/seeds15.png`). sigma_z and sigma_e give the same numbers (sigma_z proportional to
      sigma_e in the matched bunch), one test. Lattice: seed sd 0.228 %, predicted 0.403 %, chi2 4.5
      (14 dof), p 0.017: below at 5 %, the outcome written for this case. Map: 0.280 % against 0.344 %,
      p 0.38. Lattice seeds 1 to 5 sd 0.120 %, 6 to 15 0.260 %.
    - Cause search (exploratory, after the result; `step7/seeds15_instr.py`,
      `seeds15/instruments.png`). Common mode across seeds removed: prediction unchanged (0.404 %),
      not the cause. Second instrument, the sd of 1000-turn block means within each run (8 blocks,
      105 dof pooled): lattice 0.261 %, map 0.276 %; seed sd over block sd: lattice F 0.76, p 0.59,
      map F 1.03, p 0.86. The seeds of both origins scatter as independent runs by this instrument.
      The autocorrelation prediction sits high on both origins (lattice tau_int median 399 turns, map
      252, same per-run rms 0.48 %); with an 8000-turn series and a Sokal window near 2000 turns, a
      single tau_int estimate has a relative error near 1. Reading (proposal): the lattice seeds are
      independent, the tau_int instrument is the outlier. Block means have lag-1 correlation +0.26
      (lattice) and +0.23 (map), so the block sd is a lower bound by a few tens of per cent. What
      would change it: a lattice-only shared state found in the code, or a longer series where
      tau_int converges and still sits above the seed sd. Limits keep the pooled seed sd of each
      origin, not the tau_int prediction.
    - Not changed, for decision: on a ramp both origins take the lag from the twiss energy loss
      times scale^4 (utilities62 _set_ramp) while the static lattice uses the table U0, so the lattice
      lag switches at the cycle start. Map and lattice still agree with each other.
  - Ladder, each rung with criteria written before it runs:
    1. Toy, fixed energy, wake off, matched and unmatched, seeds 1 to 5, both origins, 5 damping times.
    2. Toy, ramp (cycle written by the builder, same energy ratio as the booster, ramp time in damping
       times as the booster).
       - Taper input (exploratory, 2026-12-01, CRIANN 3413187, `step7/taper_check.py`, toy sliced,
         6d twiss with mean radiation). Injection 2.193 GeV (booster ratio 20 / 45.6), top 5 GeV.
         | taper at | evaluated at | Jx | tau_x / tau_s [turns] | orbit x rms | eq emit x |
         | top | top | 0.992 | 3171 / 1567 | 0 | 40.9 nm |
         | none | top | 0.989 | 3182 / 1564 | 102.9 um | 41.0 nm |
         | injection | top | 0.989 | 3181 / 1565 | 94.2 um | 41.0 nm |
         | injection | injection | 0.992 | 37583 / 18574 | 0 | 7.87 nm |
         | top | injection | 0.996 | 37460 / 18604 | 94.2 um | 7.86 nm |
         U0 ratio 27.0 (E^4), tau ratio 11.85 (E^-3), emittance ratio 5.2 (E^2). Taper changes only the
         closed orbit; partitions, damping and emittance agree within 0.5 % in every state. The run
         code tapers once at the start energy, so on the ramp the damping is right and the top orbit
         is 94 um rms off the tapered one: 0.2 of the betatron sigma_x at top (481 um rms over the
         ring, betx 0.6 to 13.3 m, 4d twiss of toy_ring.json, element-weighted). The
         builder comment (make_toy_ring.py:212, "drives Jx below zero") does not hold for this toy
         (untapered Jx +0.989, U0 / E 6.4e-4).
       - Rung 2 design (proposed 2026-12-01, to approve; nothing built or run).
         Question: do map and lattice agree through a ramp, where K follows E^4 and delta_co E^3 in
         the map (utilities62 _set_ramp)?
         Cycle builder, one function, no FCC constant inside: input a reference cycle (here
         cycle_Z_v261_hold4s.pickle), the target line and its parameter table; output a cycle
         pickle of the same format and a table at the target injection energy.
         (a) Energy: E(t) = E_top,target * E_ref(t) / E_top,ref, ramp shape copied.
         (b) Time: each phase keeps its length in longitudinal damping times of the reference:
             flat bottom 0.6 tau_s(inj), ramp 1.9 tau_s(top), flat top 10.5 tau_s(top). Toy: 11144,
             2977 and 16454 turns, 30575 in all (tau_s from the taper table).
         Builder (2026-12-01, `_inputs/make_ramp_cycle.py`, generic `scaled_cycle()`; outputs
         `_inputs/cycle_toy_ramp.pickle`, `_inputs/toy_ramp_parameter_table.json`). One stretch
         factor, tau_s(inj) toy / booster in turns = 1.2184 (both scale as E^-3 over the same energy
         ratio): 30810 turns, flat bottom 11283, ramp 3028, flat top 16499. V(t) anchored on the
         table injection voltage (13.870 MV; 10.327 MV at top). Check: (a) E(top) / E(0) 2.279967 both;
         (b) flat bottom 0.6075 tau_s(inj) both, ramp 1.9313 (booster) and 1.9322 (toy) tau_s(top), flat
         top 10.5289 and 10.5284; (c) Qs(top) / Qs(0) 0.557429 both (builder formula). Second
         instrument, 6d twiss of the toy tapered at injection: Qs 0.033862 against 0.033798 (cycle,
         linear formula) at injection, 0.018851 against 0.018840 at top; tau_s 18573 and 1565 turns
         against 18573 and 1567 from the E^-3 scaling; U0 from I2 and twiss agree to 2e-6. The toy V
         falls further than the booster V on the ramp (0.74 against 0.90 of V(0) at top): sin(phi_s)
         at top is 0.31 on the toy, 0.61 on the booster, and Qs is the quantity kept. Figure
         `step7/rung2/cycle_toy_ramp.png`. make_toy_ring.py rebuilt with the refactored table code
         reproduces the committed toy within 6e-7 (matched strengths) and 4.8e-6 (table); the
         committed files are kept.
         (c) Voltage: Qs(t) / Qs(inj) as the reference. From Qs^2 = h eta V cos(phi_s) / (2 pi E)
             and V sin(phi_s) = U0(E) + dE/turn: V = sqrt((2 pi E Qs^2 / (h eta))^2 + (U0 + dE)^2),
             U0(E) = U0(top) (E / E_top)^4 from the line's twiss.
         (d) Taper: once at injection, as the run code does (taper input above).
         Runs: toy, wake off, matched, seeds 1 to 5, map and lattice, CRIANN. Cost from rung 1
         (15856 turns: lattice 1 h 05 to 1 h 14, map 11 min): lattice about 2 h 20, map about 25 min
         per run; requests 3 h 30 and 40 min.
         Metric and pass: lattice minus map of the 1000-turn means of sigma_z, sigma_e and mean_z at
         three points (end of flat bottom, end of ramp, end of flat top), within 2 pooled seed sd of
         the two origins (seed sd, not the tau_int prediction, see seed spread result). Printed, not
         judged: per-turn sigma_z ratio through the ramp, and the top-energy values against the
         twiss equilibrium.
         Check of the builder before any run: the cycle file reproduces (a) to (c) on its own
         numbers (energy ratio, phase lengths in tau_s, Qs(t) / Qs(inj) against the reference).
       - Rung 2 result (2026-12-01, CRIANN at 41ea1c1, lattice 3413324/26/28/30/32, map
         3413325/27/29/31/33, seeds 1 to 5, 30809 turns, no loss; h5 checksums match the site;
         script and figures `step7/rung2/rung2.py`, `rung2_test.png`, `rung2_series.png`).
         FAIL. Ends of phases at turns 11282, 14310, 30809 (`phases()` of the builder).
         Flat bottom: sigma_z and sigma_e pass (diff 0.54 pooled sd each). End of ramp and end of
         flat top: sigma_z and sigma_e fail, lattice above map by 77 pooled sd; per-turn sigma_z
         lattice / map 1.00 until turn about 12000, 1.23 at top. mean_z fails at all three points:
         lattice -26.5 mm from turn 0 to the end, map +0.03 to +0.37 mm (rung 1, no ramp, one file per origin:
         within 0.04 mm of 0).
         Observations (printed, not judged): sigma_z / sigma_e at top is 7.19 m on both origins,
         so the bucket agrees and the gap is in sigma_e. Top sigma_e: lattice 1.0256e-3, map
         8.32e-4; sig_e_eq(inj) E / E(0) = 1.0269e-3 (sigma_delta proportional to gamma). Lattice
         -0.13 %, map -18.9 %; map / lattice 0.812, close to (E_top / E_inj)^-0.25 = 0.814.
         Open, to separate before any fix: (1) map sigma_e scaling on the ramp (noise E^2.5,
         damping E^3, `_follow` on `gauss_noise_matrix` entries, energy program and the damping
         centre); (2) lattice mean_z offset with the ramp on (reference of zeta under the energy
         program, or the matched bunch generated against another lag); (3) neither origin shows a
         mean_z shift with phi_s (0.0085 to 0.31 rad) on the ramp, to explain. Second instrument
         for (1): 6d twiss sigma_delta of the toy at top.
       - Rung 2 diagnosis (2026-12-01, local, cpu kernel, scripts `step7/rung2/diag_*.py`).
         (2) explained: `_set_line_param` tapered the lattice with the reference of the optics
         file (toy_ring.json 5 GeV) before setting the run energy. The taper writes cavity
         lag_taper (-12.76 deg here, = -26.6 mm at lambda_RF 0.7499 m; measured -26.5 mm) and
         _set_ramp sets lag only. Fixed (approved): run reference particle set at load. Booster
         json is at 20 GeV, so booster injection runs were tapered at the right energy; runs at
         energy_point extraction were not.
         (3) closed: the cycle lag 180 - arcsin((U0 + dE) / V) holds the synchronous zeta; no
         shift is expected.
         (1) explained: map coefficients follow the cycle in tracking (noise row 5 x61.6, pzeta
         damping x11.8; twiss sigma_delta at top 1.0236e-3, lattice 1.0256e-3). Map at top
         8.30e-4 locally (2000 particles), unchanged with the taper fix. Map built at 5 GeV
         (rung 1 table) at fixed energy: 0.99 to 1.03e-3 with the table RF (31.78 MV), 0.81 to
         0.83e-3 with the cycle top RF (10.33 MV). Cause: the map quantum excitation is an
         emittance growth W diag(g) W^T with W and eq_emit of the table RF (`_set_map`); the
         longitudinal equilibrium emittance is then fixed while physical sigma_delta is RF
         independent. With k = Qs table / Qs actual: sigma_delta map / eq =
         sqrt((1 + 1 / k^2) / 2); ramp top k 1.796 gives 0.809 (observed 0.813), fixed 5 GeV top
         RF k 1.800 gives 0.809 (observed about 0.80). Affects every map run whose RF differs
         from the table: all map ramps, booster B7b / B7e map included (same Qs ratio 0.557).
         Fix (approved): longitudinal excitation as a delta kick projected on the synchrotron mode,
         variance 2 g / |P_z W^-1 e_delta|^2 (KNOWN_ISSUES 25). The other option, normal-mode noise
         with W and g following the RF, is right on average only and kicks zeta.
         Local check (2000 particles, 5 GeV map, turns 4000 to 12000): sigma_delta 1.030e-3 with
         the table RF, 1.027e-3 with the cycle top RF (twiss 1.027e-3 and 1.024e-3).
       - Validation (written before the runs, 2026-12-01). V1, no regression: rung 1 toy map,
         matched, seeds 1 to 5, new code; last-1000-turn means of sigma_delta, sigma_z and
         emit_x within 2 pooled seed sd of the rung 1 map seeds 1 to 5. V3: rung 2 rerun (both
         fixes), 10 runs, the rung 2 pass test above unchanged.
       - Validation result (2026-12-01, CRIANN at ee8d174, h5 checksums match the site; figures
         `step7/v1/v1.png`, `step7/rung2b/rung2_test.png`, `rung2_mean_z.png`).
         V1 PASS (new 3413949 to 3413953 against rung 1 3409988 to 3409996, seeds 1 to 5):
         diff / pooled sd sigma_delta -0.20, sigma_z -0.27, emit_x -0.74.
         V3 (lattice 3413954/56/58/60/62, map 3413955/57/59/61/63): sigma_z and sigma_e PASS at
         the three points (diff / sd +0.45 / +0.45, +0.37 / +0.15, +0.24 / +0.09); top sigma_e
         lattice 1.0241e-3, map 1.0239e-3. mean_z PASS at the end of the flat bottom (-0.22),
         FAIL at the end of the ramp (lattice -10.5 um, map +10.3 um, -27 sd) and at the end of
         the flat top (lattice +52.7 um, map +79.3 um, -25 sd; seed sd of mean_z about 1 um).
         Both origins follow the same centre shape on the ramp; at top the centre is steady, so
         the 27 um is a static offset. Rung 1 (taper and tracking at 5 GeV) passed mean_z, so
         the offset comes with taper energy != tracking energy. Open: which origin departs from
         the 6d closed orbit of the lattice tapered at injection and evaluated at top (map
         orbit terms scaled E^3 / E^4 from injection, or the lattice observation point).
       - mean_z diagnosis (2026-12-01, `step7/rung2/diag_co_top.py`, `co_top.png`): at the end
         of the flat top, cycle RF, the lattice 6d closed orbit (mean radiation, tapered at
         injection) has zeta_co -26.92 um, delta_co +2.371e-4; the map closed orbit (noise
         off, one particle, 200000 turns) has zeta_co +0.00 um. Closed-orbit gap +26.92 um,
         tracked mean_z gap +26.67 +- 1.07 um (pooled sd); mean_z - zeta_co +79.58 um lattice,
         +79.33 um map. The gap is the lattice closed-orbit shift at top (losses E^4 against a
         taper set at injection), which the E^3 / E^4 scaling of the injection orbit terms
         leaves out. End of the ramp: same mechanism expected, not measured.
         Side finding: unseeded particles hang in a LineSegmentMap with noise (xtrack 0.98.12
         and 0.119.4), xsuite/xtrack#979; `_needs_rng` now set on `line_map`, `lring` and the
         lattice with coupling noise (production runs were seeded through the quantum
         radiation model, results unchanged).
       - Fix 3, decided 2026-12-01 (option a): the map orbit terms follow the lattice closed
         orbit along the cycle instead of the E^n scaling. Design, before any result:
         - Terms: per segment `zeta_shift`, `ptau_co` (damping centre) and the closed orbit of
           the quadrupole-radiation element (x, px, y, py, delta). Energy loss E^4, damping
           E^3 and noise E^2.5 stay scaled (twiss 20 to 45.6 GeV, to 1e-3, `_set_ramp`);
           quad_rad K stays E^4, as the energy loss (not checked separately).
         - Source: rank 0, 6d twiss with mean radiation of the tracked lattice (tapered at
           injection) at K energy nodes between the cycle minimum and maximum; at each node
           the cycle voltage and the static lag that supplies the energy loss of that energy
           (orbit terms depend on energy, not on the acceleration term). Segment terms by the
           formulas of `map_segments` at the same cuts.
         - Each term follows the cycle as term(E) = term_map(E_inj) + lattice(E) -
           lattice(E_inj), linear in E between nodes; the map at injection is then unchanged,
           and the rung 1 and V1 results stand.
         - Criteria: N1, K nodes against 2K - 1: each term at the new nodes within 1 % of its
           injection-to-top change, map zeta_co at top within 0.1 um. N2 (local, no bunch):
           map closed orbit (noise off, energy program off, as `diag_co_top.py`) against the
           lattice 6d closed orbit at the end of the flat bottom, the end of the ramp and the
           end of the flat top, |delta zeta_co| <= 1 um (the seed sd of mean_z); delta_co
           reported. N3: the injection map terms equal those of ee8d174 to machine precision.
           V4 (CRIANN, 10 jobs, with the user's go): rung 2 rerun, pass test unchanged.
         - Change after a result (2026-12-02): the quadrupole-radiation closed orbit keeps
           the map's own orbit (lring at injection, E^3), as at ee8d174. At top the lattice
           orbit change put about 1e-4 m in x at the segment entrances, an orbit the map
           particle does not follow (its own stays within 3e-6 m), while the term radiates
           from the offset to that orbit. Fix 3 then holds `zeta_shift` and `ptau_co` only.
         - Local result (2026-12-02, `step7/fix3/check_fix3.py`, `step7/fix3/n2.png`, the
           N2 numbers from `step7/rung2/diag_co_top.py --turn`): N3 PASS, both terms
           unchanged while the energy is the injection one (difference 0). N1 PASS with
           ORBIT_NODES = 9 against 17: 0.39 % (ptau_co), 0.29 % (zeta_shift) of the
           injection-to-top change; K = 5 failed (1.5 %, 1.2 %). Nine twiss take 0.8 s.
           N2 PASS, map - lattice zeta_co +0.02 um (end of the flat bottom, -60.35 against
           -60.37 um), -0.16 um (end of the ramp), -0.17 um (end of the flat top, -27.09
           against -26.92 um; before fix 3 the map had 0.00 um); delta_co within 3e-7.
           The three points lie on nodes (injection and top energy): the interpolation in
           between is tested by N1 and V4 only. Instrument note: in one process, changing
           the time after removing the energy program, or setting it again, leaves the
           test particle oscillating by mm (cause not found, test scripts only; production
           keeps its energy program), so N2 uses one fresh process per point.
         - V4 result (2026-12-02, CRIANN at e0bd257, lattice 3414847/49/51/53/55, map
           3414848/50/52/54/56, seeds 1 to 5, 30809 turns, no loss; h5 checksums match the
           site; `step7/rung2/rung2.py` unchanged, figures `step7/v4/rung2_test.png`,
           `step7/v4/mean_z_v3_v4.png`). PASS on all nine. diff / pooled sd, sigma_z,
           sigma_e, mean_z: end of the flat bottom +0.45, +0.45, -0.22; end of the ramp
           +0.37, +0.16, -0.43 (V3 -27); end of the flat top +0.26, +0.11, +0.40 (V3 -25).
           Top mean_z lattice +52.7 um, map +52.2 um (V3 map +79.3 um). Map - lattice of
           the seed-mean mean_z, 200-turn running mean, within about 8 um on the whole
           cycle, centred on 0. Lattice runs bit-identical to V3 (fix 3 is map only); map
           flat bottom values as V3 (N3). Top sigma_e lattice 1.0241e-3, map 1.0238e-3.
           Run time lattice 2 h 00 to 2 h 16 (4 x 28 cores), map 17.5 to 19 min.
           Rung 2 passes.
    3. Booster at a high fixed energy (equilibrium within about 500 turns), a few CRIANN jobs.
       - Rung 3 design (proposed 2026-12-02, to approve; nothing run). Question: do map and
         lattice agree on the booster where the energy loss per turn is large (U0 / E 1.4e-2,
         40 times the Z extraction value), so the lumped loss and orbit terms of the map are
         under the most strain?
         Point: W extraction of the parameter table, `MODE=w ENERGY_POINT=extraction`, same
         V26.1 lattice json (table U0 1.700 GeV equals the Z extraction 35.45 MeV times
         (120 / 45.6)^4 = 1.701 GeV). 120 GeV, V 1.964 GV, Qs 0.0540, tau_s 70.6 turns, tau_x
         141 turns (table times / T0 302.4 us). Lattice tapered at 120 GeV (KNOWN_ISSUES 24
         fixed), fixed energy.
         Runs: `submit_tmci.sh`, WAKE=0, IBS=0, DAMPER=0, CHROMA=1, quantum on, 20000
         particles, matched, 2000 turns (14 tau_x, 28 tau_s), seeds 1 to 5, lattice and map:
         10 jobs. Cost from rung F (5.1 s per turn on 4 x 28): lattice about 2 h 50, request
         4 h 15; map request 1 h. Smoke first on the CRIANN debug queue: 4 turns, both
         origins, no loss, RF voltage and lag printed.
         Metric and pass (as rung 2): lattice minus map of the 1000-turn means (turns 1000 to
         1999) of sigma_z, sigma_delta, mean_z and emit_x, within 2 pooled seed sd. Printed,
         not judged: both origins against the 6d twiss equilibrium of the lattice (sigma_delta,
         emit_x, zeta_co); particles lost; per-turn sigma_z ratio.
         Reading: a fail on mean_z or sigma at this point with a pass at Z extraction
         (corrected map, stored rung F lattice) points to a term that grows with U0 / E.
       - Rung 3 results (2026-12-02 to 2026-12-04, CRIANN; designs and scripts in
         `~/fccee/scratch/rung3`, `~/fccee/scratch/rung3t/{eqlin,qlat,segq,fix,lag}` on the
         site, each with its design.txt written before its run). diff / pooled sd, sigma_z,
         sigma_e, mean_z, emit_x:
         - Untapered (3415216-25, 5f6611e): +11.89, +0.11, +5.00, +2.79: FAIL (map sigma_z
           -0.91 %). Tapered (`--taper 1`, 3416382-91): +11.29, -4.54, -34.98, +0.77: FAIL.
         - Discriminating runs: map and lattice longitudinal one-turn matrices equal (mode
           ratio 3e-5 tapered), Qs against amplitude parallel: not R, not RF curvature.
         - Linear equilibrium of the map from its own elements (3417376): sigma_delta equal
           to the tracked one (0.02 %), sigma_z / sigma_delta 0.84 % / 1.10 % below the
           lattice. xtrack twiss `radiation_method='full'` overestimates sigma_delta by 2.1 %
           (against an own Lyapunov solve of the same excitation and the tracked lattice;
           not reported upstream).
         - Map noise forced to the lattice longitudinal equilibrium (scratch wrapper, tapered,
           3418003-07): sigma_z +1.31, sigma_e +1.35 PASS, mean_z -43.9.
         - Per-segment lattice diffusion on the map, linear (3418192): tapered within 0.005 %
           of the lattice, untapered ratio -0.054 %: the noise formula (mode-projected delta
           kick with growth shares), not the lumping.
         - Fix 29da1ab (physics change, every map result with quantum noise): each map
           segment takes the lattice quantum diffusion over the segment (`segment_diffusion`).
           Validation (map 3418340-49 against the lattice runs above): untapered -0.92,
           -1.72, +0.16, +0.97 PASS; tapered +0.83, +0.91, -34.75, +0.52: mean_z FAIL.
           Cut scan (3418564): ratio residual -0.054 % at 4, 8, 16 cuts (not lumping);
           sigma_z and sigma_delta move by -0.25 % from 4 to 8 cuts, sigma_x +0.88 % at 16
           uneven cuts (open; production uses the default cuts).
         - Tapered mean_z: map closed orbit +13.562 um off the lattice at every cut, ptau
           equal (3418336/37). The taper's cavity `lag_taper` (-0.013028 deg, 3418625) is
           -13.5619 um at 800 MHz, absent from the map RF lag (table U0): KNOWN_ISSUES 27.
           Fix: the map lag adds the lattice lag_taper, also on the ramp. Toy: orbit offset
           -0.051 um before, 0.000 um after; toy map ramp runs. Untapered unchanged
           (lag_taper 0). Tapered validation (map 3418673-77 at d051410 against 3416382-90):
           sigma_z +0.83, sigma_delta +0.91, mean_z +0.69, emit_x +0.52 sd: PASS.
         - Bunch mean_z against the twiss zeta_co (printed, not judged; both origins equal):
           +126.9 um untapered, +125.5 um tapered. The potential well of the sinusoidal RF
           (sin phi_s 0.867, linear sigma_z of the twiss, no wake) gives +87.7 and +86.9 um
           (`rung3t/meanz_rf/meanz_rf.png`): RF curvature, 69 % of the offset. The other
           39 um, equal in both tapers, is not explained.
         - Open: the cut dependence of the map equilibrium (`rung3t/cuts/design.txt`).
           Damping per mode (3418626) equal to 1e-7 at 4 and 8 cuts while sigma_z,
           sigma_delta move -0.25 %: not damping. 16 cuts: x damping -0.098 % predicts
           sigma_x +0.05 % against +0.81 %: unexplained. Next candidate (untested): map
           segment matrices between cuts against the lattice's.
         - Map reruns at 6d64cfa against the stored lattice seeds (CRIANN 3421550-70, design and
           test written before the runs, `rerun/design.txt`). Rung 1: 16 of 16 PASS. Rung 2: 9 of
           9 PASS; top sigma_z, sigma_e -1.57 sd (V4 +0.26, +0.11), map +0.39 % above the lattice.
           Rung F: sigma_z, sigma_e FAIL as written, +3.11 / +2.69 sd matched, +2.68 / +2.58 sd
           unmatched (map 0.13 to 0.27 % below the lattice, 3 seeds); mean_z, emit_x PASS.
           Proposal: the same order as the cut dependence at W; the segment-transport test
           covers W, Z and the toy.
         - Segment transport test (CRIANN 3423623-25, `rung3t/cuts/design.txt`, `segtrans.png`):
           map noise as injected = lattice Q_k with map transport in every case (noise
           convention excluded). W: map transport alone gives the cut scan values to three digits
           (default cuts +0.095 / +0.149 %, 8 cuts -0.156 / -0.102 % sigma_z / sigma_pzeta);
           one-turn x block differs by up to 2.7 at default cuts (3.4e-2 at 8 cuts). Z
           extraction and toy: linear map equilibrium = lattice within 1e-5 in z.
           Rung F: the stored lattice runs (4597c09) predate the KI 24 fix (f7158fb, taper at
           the 20 GeV file energy); the rerun design reused them wrongly. Rung F verdict needs
           lattice runs at the current code.
         - Rung F lattice rerun at 6d64cfa (3425666-71, `rerun/design.txt`, `F2_test.png`):
           sigma_z / sigma_e FAIL, +9.40 / +8.15 sd matched, +4.45 / +4.71 sd unmatched (lattice
           0.32 to 0.35 % above the map); mean_z, emit_x PASS. KI 24 moved the lattice +0.2 %.
           Against the linear equilibrium (2.54732 mm, both origins within 1e-5): lattice
           +0.17 to +0.34 %, map -0.05 to -0.14 % (`F2_vs_linear.png`). Map seeds 4-13 at Z
           running (`rungF2/design.txt`).
         - W segment transport (3425943, `rung3t/chroma/design.txt`, `chroma_test.png`): the map
           phase advance of each segment exceeds the lattice's by dnq[1] d + dnq[2] d^2 / 2, d the
           closed-orbit delta at the segment exit, within 4.3e-4 relative in every segment with an
           error above 1e-3. dnq[0] is the 6d closed-orbit phase and holds that shift already: the
           chromatic phase is counted twice (KNOWN_ISSUES 28). One-turn tune error at W: default
           cuts Qx -0.028, Qy -0.054; 8 cuts Qy -0.017. End optics (1e-4) and x-z blocks excluded.
         - KI 28 fix (user go 2026-12-04): each segment's phase is expanded about its exit
           closed-orbit delta d_b, c0 = mu_co - Q' d_b + Q'' d_b^2 / 2, c1 = Q' - Q'' d_b,
           c2 = Q'', Q' and Q'' the segment derivatives at d_b; the 4d twiss scan keeps its
           5e-4 step and +-2e-3 margin, now around the closed-orbit deltas (d zeta / d delta
           from the same 9 points as before). Fixed energy: the expansion holds at the build
           energy; on a ramp it stays at the build (injection) energy.
           Benchmark (written before the fix runs):
           B1 linear phase, `chroma.py` at the fix, W untapered, default and 8 cuts: per segment
              |mu_map - mu_lat| <= 1e-5 (2 pi units) in x and y. Reference: the T1 residual was
              below 1e-6, so 1e-5 leaves a factor 10 for the fit.
           B2 fit convergence (same job): Q', Q'' at d_b with the scan step halved and with a
              sixth-order fit; printed, judged: Q' change <= 1 % in segments with |Q'| > 0.1.
           B3 linear equilibrium, `segtrans.py` at the fix, W, Z, toy, default and 8 cuts: W map
              transport (b) within 1e-4 of the ring in sigma_z, sigma_pzeta, sigma_x (before
              +0.095 / -0.156 %); Z and toy unchanged within 1e-5 of 3423624-25.
           B4 tracking: rung 3 map runs (W untapered and tapered, 5 seeds each, as 3418340-49 /
              3418673-77) against the stored lattice runs, rung 3 test unchanged. Printed, not
              judged: new - old map.
           Benchmark result (patched copy in CRIANN scratch, 3426315-18, `rung3t/ki28/`):
           B1 PASS: max |mu_map - mu_lat| 9.4e-7 (default cuts), 1.8e-6 (8 cuts); one-turn tune
              error at W from Qx -0.028, Qy -0.054 to below 3.5e-6.
           B2 half step PASS (1.9e-3, 2.3e-3); sixth order FAIL: Q' at d_b moves 1.3 % / 1.5 %
              (criterion 1 %). The quartic over +-9.1e-3 is not converged in order.
           B3 W FAIL: map sigma_z, sigma_pzeta against the ring unchanged within 1e-8 (+0.095 /
              +0.149 % default cuts, -0.156 / -0.102 % 8 cuts); sigma_x moves (-0.072 / +0.054 %).
              One-turn x, y blocks fall from 2.7 / 1.6 to 0.11 / 0.21; z (9.8e-4) and z-x
              (2.0e-2) blocks unchanged. The W longitudinal cut dependence is not from the
              betatron phase: the attribution in the segment transport reading was wrong.
              Z and toy PASS: unchanged within 3e-6.
           Not committed; B4 not run.
           Change after B2 (user go 2026-12-04, documented as a change after results): each
           segment's Q', Q'' come from a quartic over +-2e-3 about its own closed-orbit delta
           (the window of the code before KI 28), shared 5e-4 scan. B1, B2 rerun unchanged on
           it (3426414). Toy smoke: B2 2.8e-7 / 1.2e-6.
           W longitudinal source (`rung3t/ztrans/design.txt`, 3426413): segment transport (b)
           rebuilt with map blocks swapped for the lattice's (z, z-x, x-z, z and z-x, all);
           L1 slip slope at delta 0 against the closed orbit, L2 missing x-z terms, L3 other.
           Rung F v2 (`rungF3/design.txt`): resolution 0.1 % confirmed; map pilot 3426409-11.
           Results: B1 PASS (9.4e-7, 1.8e-6), B2 PASS (half step 5.4e-6 / 9.8e-6, sixth order
           1.1e-5 / 4.1e-5) on the local fit (3426414). Block swap (3426413, `ztrans.png`): the
           lattice z block alone brings the W map sigma_z, sigma_pzeta within 4e-6 of the ring
           at both cut sets; z-x, x-z no effect. L1 at the exit delta FAILS its 10 % criterion;
           the [4, 5] differences lie between the entry and exit predictions. B3 W stays
           FAIL: its source is the z block, which KI 28 does not touch (unchanged within 1e-8).
           Scope change (user go 2026-12-04, after the results): B3 W is moved out of KI 28 to
           KNOWN_ISSUES 29 (map z block); KI 28 is judged on B1, B2, B3 Z and toy (all PASS) and
           committed; B4 runs at the commit, its design unchanged.
           KI 29 test (`rung3t/ki29/design.txt`, written before the run): single z-block entries
           swapped; L1b path slope, sum over the segment elements of s_e(0) - s_e(d_e).
           Submitted at 579bbfa: B4 3426668-72 (untapered), 3426673-77 (tapered); KI 29 3426678.
           Rung F v2 stage 1 (3426409-11, `rungF3/pilot_4000.png`): 2000-turn blocks correlated
           (lag-1 +0.24), 4000-turn blocks sd 0.20 %, SE per run 0.10 %; stage 2 needs 8 runs
           per origin for 0.1 % (map: 3 pilot runs plus 5; lattice: 8 runs, about 27 h each).
           B4 (3426668-77 at 579bbfa, `rung3t/b4/`, rung3.py unchanged): untapered sigma_z -0.92,
           sigma_e -1.72, mean_z +0.02, emit_x +0.06 sd; tapered +0.84, +0.92, +0.69, +0.79 sd: PASS.
           New - old map: sigma_z, sigma_e within 3e-5, mean_z within 0.3 um, emit_x -0.6 to
           +0.8 % per seed (the betatron tune).
           KI 29 (3426678, `rung3t/ki29/z29.png`): [5, 5] swapped alone brings sigma_pzeta within
           4e-6 of the ring and sigma_z within 1.5e-4 (default cuts) / 5e-5 (8 cuts); [4, 5]
           the rest; [4, 4], [5, 4] nothing. No single entry passes at both cut sets as written.
           L1b FAIL (P 20 to 50 % above the [4, 5] difference). The [5, 5] difference rises with
           the closed-orbit delta (printed, not judged); candidate, untested: the delta
           dependence of the radiation loss.
           Rung F v2 stage 2 at 579bbfa (user go 2026-12-04): map 3427338-42 (seeds 24-28),
           lattice 3427343-50 (seeds 21-28).
           KI 29 [5, 5] test (`rung3t/ki29b/design.txt`, written before the run): the linear part
           of d loss / d delta, local in the lattice, spread by loss share in the map; H4a bend
           loss, H4b quadrupole radiation on the dispersive orbit. CRIANN 3427445 at 579bbfa.
           Result (3427445, `rung3t/ki29b/z29b.png`): H4b holds, P_b within -2.1 to +5.1 % of the
           [5, 5] difference in every segment above 1e-5; H4a 1 % of it. Instrument (element sum)
           FAIL as written: it misses the quadrupole term, which enters through the dispersion
           (x-z cross terms); the miss equals that term within 2.6 %. Per-class sums not read.
           Map dispersion fix (KNOWN_ISSUES 30, 31; scratch step7/disp/design.txt, written before the
           runs, user go 2026-12-04): F1 thin symplectic DispersionShift around each main segment,
           F2 no dispersion on the RF segment, F3 (added after D1, documented) px, py damped with x,
           y. D0 PASS (symplecticity 2.86e-3 -> 4.9e-6), D3 PASS, D2 sigma_x W tapered, Z PASS
           (3427648-50); W untapered sigma_x -0.074 % left in the x block (damping placement).
           qrad (3427820-21, step7/qrad/design.txt): quadrupole radiation off brings the W untapered
           x damping placement mismatch from 0.272 to 0.0014 (criterion 0.1): supported.
           F4 SegmentLinear (KNOWN_ISSUES 29; step7/segmat/design.txt, written before the runs,
           user go 2026-12-05 with r3: off in ramp runs). G1 toy test PASS at 4 and 11 segments
           (instrument changed to central differences after results, documented: the forward
           differences were in round-off at 11 segments). G2 PASS: W c0, c8, W tapered, Z sigma_x,
           sigma_z within 1e-6 of the ring (3427822-23). G3 PASS: W sigma_z, sigma_pzeta (3427824).
           G4 PASS: B1 8.4e-12, delta_co within 7.8e-12 of 3426414 (3427825). G5: the radiation-off
           guard reads 4e-3 to 0.67 where the optics agree to 8e-12 (closed-orbit delta profile);
           removed (user go 2026-12-05), |C - I| printed per segment at build.
           The bisect 1.46-turn tau_x at f7158fb used the forward-difference test: likely the same
           round-off, not rerun.
           Committed e79ce87 (user go 2026-12-05), deployed on CRIANN. Upstream: xsuite/xtrack#983
           (energy change inside a LineSegmentMap with dispersion moves x by D delta_change).
           Rung 1 and rung 3 map reruns at e79ce87 (`final/design.txt`, written before the runs):
           CRIANN 3427892-901 (toy matched, unmatched 1-5), 3427902-11 (W untapered, tapered 1-5).
           Result (`final/final_tests.png`): rung 1 16 of 16 PASS (-0.29 to +0.34 sd); rung 3
           untapered PASS (+0.10 to +0.49 sd), tapered PASS (+0.87 to +0.97 sd, B4 +0.69 to +0.92).
           New - B4 map, W untapered: sigma_z -0.100 %, sigma_e -0.154 % (G3 predicted -0.095,
           -0.149 %); emit_x shifts below the 5-seed resolution (SE 0.14 / 0.24 %).
           Rung F stage 2 map 3427914-21 (seeds 21-28) and rung 2 map 3427922-26 at e79ce87
           (user go 2026-12-05; earlier stage 2 map runs predate F1-F4).
           Rung 2 at e79ce87 (`final/out/R2`): 9 of 9 PASS; top sigma_z, sigma_e -1.51 sd (before
           -1.57), map still +0.38 % above the lattice at top (F4 off on the ramp): open reading.
           Rung 2 top resolution test (`rung2top/design.txt`): stage 1 over the flat top (turns
           22147-30809, 2000-turn blocks), lattice - map -0.09 % +- 0.15 % (95 %): UNRESOLVED,
           the -0.38 % of the last 1000 turns not seen. Stage 2 (user go 2026-12-05): seeds 6-12
           both origins at e79ce87, CRIANN 3429240-53.
           Rung F v2 stage 2 (`rungF3/stage2.png`): lattice - map e79ce87 sigma_z -0.070 %
           [-0.154, +0.015] %, sigma_e -0.069 % (579bbfa map -0.071 %): PASS. Run-mean Welch
           gives the same intervals; no run-level variance excess (lattice 0.57, maps 1.08).
           Rung 2 top stage 2 (`rung2top/s2/stage1.png`): lattice - map sigma_z -0.078 % +-
           0.098 % (95 %): PASS as written. Run-mean Welch cross-check (`s2/check.png`, added
           after): [-0.217, +0.062] %, UNRESOLVED; verdict withheld. Lag-1 on 4 blocks per run
           is biased to -0.31 for independent blocks; the "420-turn period" is the alias of the
           breathing at 2 Qs (26.6 turns).
           Decay test (`rung2top/decay/`): fitted relaxation map / lattice 0.96 [0.94, 0.99]
           (sigma_z and sigma_e); not seen model-free (`split/transient.png`: window
           differences -1.5, -1.6, +4.7 %).
           Damping split, noise off (`rung2top/split/`, CRIANN 3429398 lattice, 3429399 map):
           tau map / lattice z 1.0015, x 0.9967, y 1.0000. Lattice = twiss at top to 0.1 turn;
           map = injection twiss x E^3 to 0.2 turn. Cause: the ramp map kept the injection
           partition (KNOWN_ISSUES 32); predicted sigma_z gap at top -0.075 %, measured -0.078 %.
           Fix a6e5043: damping from the lattice damping constants at the 9 _lattice_orbit
           nodes (interpolation error 3e-5; local smoke run factors equal twiss to 1e-5).
           Re-check (written before the run): map rerun 3443203, pass if |tau map / lattice -
           1| <= 2e-4 in z, x, y.
           Result (`split/fix/split.png`): tau map / lattice - 1 z -1.5e-4, x -5.7e-6, y +8.8e-7
           (before +1.5e-3, -3.3e-3, +1.7e-5): PASS. Residual z -1.6e-4 of the map against its
           own nominal rate, present before the fix (-1.3e-4): open.
           Fixed-energy map, noise off (`rung2top/fixedE/`, CRIANN 3443261 2.193 GeV, 3443263
           5 GeV): at 5 GeV tau / twiss - 1 z -3e-6, x -3.6e-5, y -3e-6: the map elements give the
           twiss rate; 2.193 GeV below resolution. One-turn eigenvalues of the ramp map at top:
           the quadrupole radiation delta_co lags the map orbit by 8.65e-6 (KNOWN_ISSUES 33);
           with it on the orbit tau_z 1564.562 (nominal 1564.56). Fix, re-check pass if |tau map /
           lattice - 1| <= 5e-5 in z, x, y.
           Fix 12b482c; re-check 3443310 (`fixedE/recheck/split.png`): tau map / lattice - 1 z
           -2.8e-6, x -5.6e-6, y +8.8e-7: PASS. Ramp map damping now equals the lattice at top.
           Noise on at 12b482c (`rung2top/noiseon/`, map seeds 1-12, CRIANN 3443323-34): paired with
           e79ce87, sigma_z -0.0738 %, emit_x +0.3285 % (95 % +-1e-4 %). FAIL against the written
           predictions (rounded tau); from unrounded tau the shift equals the damping change to
           1e-6 (sigma_z, emit_y), 2e-6 (sigma_e), 2.2e-5 (emit_x, open). Lattice - map at top
           -0.004 % +- 0.098 % (before -0.078 %). Map run-mean variance excess 3.1 still open.
           Three reviews (physics, statistics, code; 2026-12-06): the stage 2 test's 0.098 % is
           too narrow (z instead of t, block correlation ~900 turns, biased lag-1 gate). Instrument
           from now on: Welch on run means. Rung 2 top lattice - map (12b482c) sigma_z -0.022 %
           [-0.159, +0.115] %: UNRESOLVED against 0.1 % (about 23 runs per origin needed). Rung F
           v2 under run means (`rungF3/stage2.py`, rerun 2026-12-07): -0.070 % [-0.154, +0.014] %,
           half-width 0.084 %: PASS holds. emit_x 2.2e-5 paired residual: the ramp-end transient
           (turns 28000-30809: -0.9e-5).
           Fixed-energy map seeds (`rung2top/fixedEseeds/`, 5 GeV, 40000 turns, CRIANN 3446281-92,
           design before the run): T1 window correlation r +0.23 PASS; T2 1.94 FAIL as written (>
           1.92), calibrated null (fitted OU, post hoc) p 0.09; T3 (check.py estimator) 1.81. No slow
           map component at fixed energy; the rung 2 excess 3.1 is a 5-10 % value under the model.
           RF energy gain (`rung2top/rfgain/`, code reviewer; H_A delta_co must follow the
           accelerating orbit, predicted +0.3 to +0.7 % map / lattice sigma_z^2 drift; H_B static
           centre right): drift across the acceleration -0.0005 % (sigma_z^2), -0.002 % (sigma_e^2),
           noise off 3443310 vs 3429398: H_B, no change.
           Low items (`rung2top/lowitems/`): quad_rad x_co .. py_co at the local orbit move tau by
           <= 6e-7; segment loss shares bounded by the 2e-8 orbit match: no change.
           KNOWN_ISSUES 34 (`rung2top/diffusion/design.txt`, written before the code): ramp map noise
           from the node segment diffusion in the map's normal form, plateau nodes. C1, C2 local
           (C1a, C1c FAIL as written, causes in the design: reference energy 7.5e-12, nodes at the
           cycle energy of their turn). Predicted paired new / old at top: emit_x -0.2577 %,
           sigma_z, sigma_e -0.0456 %, emit_y 0. Committed 5e5c4cb. C3 (CRIANN 3446337-48,
           `diffusion/c3.png`): paired new / old emit_x -0.2574 %, emit_y 0.0000 %, sigma_z
           -0.0457 %, sigma_e -0.0456 %, each within 3.3e-6 of the prediction: PASS. Lattice - map
           on run means: sigma_z +0.024 % [-0.114, +0.161], emit_x +0.031 % [-0.254, +0.316]:
           consistent with 0, half-width above 0.1 % (unresolved at 12 seeds).
           Rung 2 top closed as consistent with 0, not resolved at 0.1 % (user go 2026-12-07; 0.1 %
           needs about 23 runs per origin).
           Rung 4 design (`step7/rung4/design.txt`, user go 2026-12-07): E9 repeat at 5e5c4cb on
           CRIANN, `submit_wake_beta_bench.sh e9` unchanged, both origins, seeds 1-3; instrument
           check (wake-off drift < 2e-5) then the E9 pass |r_map - r_lat| <= 2 sqrt(var_map / 3 +
           var_lat / 3) per plane and N. Smoke on the debug queue first.
           Rung 4 result (`step7/rung4/`, CRIANN 3447790-812 map, 3448476-87 lattice): instrument check
           fails in x (wake-off drift up to 3e-4, Q''x decoherence): the rung does not decide. y gap
           map - lattice +0.63, +0.60, +0.62 m at 1e9, 5e9, 1e10, in dQ (X, sigma_z equal to 1e-4).
           Bisect (3451520-41): the gap enters at e45a7b6 (+0.575 m); finer cuts do not move it
           (3451596-601). Wake at the kick point (3451653-54): gap stays, r moves with the position on
           both origins. Factor test (3452851-58): without the longitudinal wake the position
           dependence goes (D y -0.10 m against -2.99) and the y gap closes (lattice 3452924: +0.06 m).
           Longitudinal wake only (3452925-27): map dQy -2.98e-5 at the line end, lattice -1.8e-6;
           6D twiss of the lattice with the mean loss -1.34e-6. Cause: KNOWN_ISSUES 35 (Montague A
           terms at the map cuts; (A - A_cav) / 4 pi gives the missing term to 0.003 in all four
           cases). Fix F1 (`rung4/f1/design.txt`, criteria before the runs; V2 bound set from h before
           results, the 20 % bound was below the instrument resolution): map runs 3453136-40, V1 y gap
           +0.065 (end), +0.084 m (kick) < 0.15: met; V2 longitudinal-only dQy within 4e-7 of the 6D
           twiss < 7.6e-6: met. The position dependence of r is physical (map -3.02, lattice -3.04 m in
           y): the benchmark needs r' = -(Q_on - Q_long) / X. Open: D' y -0.26 m (map, unchanged by F1);
           lattice longitudinal-only run at the kick point submitted. x: map - lattice +0.37 / +0.22 m,
           x instrument.
           Rung 4 repeat (`step7/rung4e10/design.txt`, user go 2026-12-09, criteria before the runs):
           b939dd7, `submit_wake_beta_bench.sh e10`, CRIANN 3453563-92; lattice e9 runs 3448476-87
           reused (lattice path unchanged). Instrument: y wake-off drift below 2e-5 on all six runs
           (max 0.68e-5); x fails as expected (12e-5 to 29e-5). `bench_wake_beta.py --reference
           longitudinal`: y beta_eff map 69.230 +- 0.027, lattice 69.205 +- 0.019 m, lattice - map
           -0.025 (limit 0.038): PASS. r' y map - lattice -0.082, -0.022, +0.037 m at 1e9, 5e9, 1e10,
           inside the seed limit and h. Wake-off reference: y -0.032 (limit 0.047), the +0.65 m gap
           is gone. x (reported): +0.264 (limit 0.693). Rung 4 closed for the map
           (`rung4e10/rung4e10.png`).
           Rung 5 design (`step7/rung5/design.txt`, proposed 2026-12-09, to approve; nothing run): B7b
           n25 repeat at b939dd7, lattice seeds 1-3, map seeds 1-12, Welch on flat-top run means for
           emit_x, sigma_delta, sigma_z (interval holds 0; half-width against 0.1 % reported), window
           on every turn. About 12100 lattice core-hours. B7e (wake off) repeated only after a fail.
           Rung 5 result (user go 2026-12-09; f6ee37d, smoke 3456405-06, CRIANN 3456428-42,
           `step7/rung5/`, analysis written before the results): all 15 runs complete, 20000 of 20000
           alive. C1 window PASS (head at most +20.48 mm, tail at least -16.54 mm). C2 flat top,
           lattice - map, Welch 95 % (3 lattice, 12 map seeds): emit_x +0.399 % [-0.532, +1.331],
           sigma_e +0.061 % [-0.352, +0.475], sigma_z +0.037 % [-0.166, +0.239]: PASS; half-widths
           0.93, 0.41, 0.20 % > 0.1 %: consistent with 0, unresolved at 0.1 %. Against B7b (ae016de):
           sigma_z +0.16 % -> +0.037 %, flat-top mean_z +0.17 -> +0.004 mm. Plateau emit_x seed-mean
           drift (-0.3 % near turn 10000) is seed noise (paired seeds -0.11, +0.07, -0.70 % at turn
           9000, map seed sd 0.63 %).
           Rung 4 lattice, longitudinal wake only at the kick point (3453224): r' y lattice 69.002 m (map
           69.057), at the line end 69.249 (map 69.317). D' y -0.247 lattice, -0.260 map: the position
           dependence is on both origins, physics of the model, not a map defect.
           Close or more seeds (2026-12-11): three independent reviews (physics, statistics, adversarial;
           scratchpad `step7/review_r5_stats/`) all say close, no seeds. Step 7 written criterion (:1158,
           2 sqrt(var_lat / 3 + var_map / 3)) met: limits emit_x 0.59, sigma_e 0.27, sigma_z 0.13 %, gaps
           +0.40, +0.06, +0.04 %. The 0.1 % target first appears as a design resolution (rung F v2, :2388),
           not derived from a step 10 need. 0.1 % at 95 % needs 5 to 12 lattice seeds for sigma_z, 18 to 76
           for sigma_e, about 82 for emit_x (measured seed sd). Combining rungs is post hoc. Watch item,
           post hoc, not significant: lattice sigma_z slope over the flat top +0.17, +0.57, +0.45 % against
           map +0.02 % (Welch p 0.06), from an excursion shared by lattice seeds 2 and 3 at turns 23600 to
           24700. Check it on any later lattice ramp.
           B7b (:1293, "FAIL as written until the user decides") and B7e: superseded by rung 5 at f6ee37d
           (B7b repeat after KI 23 to 35); B7e (wake off) not repeated, as the rung 5 design says for a pass.
           Closure (user, 2026-12-11): on the booster Z ramp (2.5e10, wake on, quantum on, IBS and damper
           off, Q' production), flat-top lattice - map is consistent with 0. 95 % Welch, 3 lattice and 12
           map seeds: emit_x [-0.53, +1.33] %, sigma_delta [-0.35, +0.48] %, sigma_z [-0.17, +0.24] %. Not
           resolved at 0.1 %. Not validated: IBS on a ramp, 1e11, the damper, the map at Q' != 0 against the
           lattice for the transverse wake (step 9.6, test before step 10), rung 4 x (Q''x instrument).
    4. Booster Z fixed energy (E9 repeat). 5. Booster Z ramp (B7b / B7e repeat).
  - Rung 1 criteria (written before any toy run): per turn, |sigma_z lattice / map - 1| and
    |sigma_delta lattice / map - 1| within 2 seed sigma of 0 over the whole run, matched and unmatched;
    mean_z and the turn-averaged corr(z, delta) equal within 2 seed sigma; equilibrium sigma_delta and
    emit_x within 2 seed sigma of the twiss equilibrium on both origins. The breathing of the unmatched
    bunch (amplitude and phase) equal on both origins within 2 seed sigma.
  - B implemented (2026-11-27, not yet committed): `map_cut_indices` (start, kick point, cavity
    alone), map always segmented, ramp per segment, IBS kick inserted before the kick-point segment,
    wake beta at the line end on both origins, alpha_p from twiss. Smoke on the booster map running.
  - A, targets inconsistent as written (found while sizing the toy, before any run). Linear synchrotron
    motion gives V cos phi_s = E Qs sigma_delta / (sigma_z / lambda_RF), so the energy loss per turn is
    U0 / E = tan phi_s Qs sigma_delta / (sigma_z / lambda_RF) and the longitudinal amplitude damping
    time tau_s = 2 / (J_s U0 / E) turns depends on these numbers only, not on the ring size or energy.
    Booster at injection: tan phi_s 0.0204, Qs 0.0338, sigma_delta 1e-3, sigma_z / lambda 0.0107 give
    U0 = 1.29 MeV (table 1.312) and tau_s 15500 turns (run inputs 15250). A toy with the same Qs,
    U0 / V, sigma_delta and sigma_z / lambda damps as slowly as the booster. Damping 30 times faster
    needs one of them changed. Open for the user; proposal: keep Qs and the start point (they set the
    tilt a), raise sin phi_s to 0.3 and lower f_RF to 400 MHz: U0 / E = 2.0e-3, tau_s about 500 turns.

### Step 8: analysis (19)

- Mode-0 reference, saturated-growth fit, `output_live.h5`, `has_code` over all jobs, `VERSION` rule.
- Levels: derived (Sacherer, TMCI condition, microwave criterion) or labelled and kept out of verdicts.
- Benchmark: `check-analysis` on stored runs; synthetic signals with known growth and saturation.
- Design (2026-11-25, written before any change; for the user's approval):
  - State at `b60eedd`, from the code:
    - Mode-0 reference: the betatron line of each group is measured on its lowest-N run
      (`views.py` `metrics`), then each run takes the strongest line within +-4 Q_s (`metrics._line`).
      A lowest-N run already shifted, or a mode -1 line stronger than mode 0 near the crossing, moves the
      result; which of the two causes R-0004's high reading is not known.
    - Growth rate: linear fit of the log of the 100-turn block maximum over the second half of the run
      (`metrics.growth_rate`). A run that saturates before mid-run gets the slope of its plateau.
    - Levels in `studies/v22_*.yaml`: growth 2e-4 /turn (not derived), mode-0 shift -1.0 Q_s (mode 0
      reaching the unperturbed mode -1; approximate, mode -1 moves too), emittance ratio 1.0 (set after
      R-0004), sigma_delta ratio 1.05 (not derived).
    - `output_live.h5`: no longer written since step 1 (turns appended to `output_combined.h5`);
      `runio.output_file` reads the larger of the two for older runs. Nothing to change; checked in B8b.
    - `VERSION` bumped at each summary change since step 0 (7, 8, 9). `has_code` reads the last job's
      commit (`build_run_index.py` `last_with`); since step 1 a resume with another commit is refused, so
      only runs before v23 can mix commits.
  - Fixes:
    1. Growth rate: fit over the exponential phase only, from the turn where the envelope first exceeds
       e times its initial level to the last block before its maximum; at least 3 blocks, else NaN with
       the reason. The fit also returns its standard error.
    2. Mode 0: reference line from the wake-off run of the group when there is one, else the lowest-N
       run with the column labelled so. The mode is followed by continuity from low to high N (nearest
       line to the previous run's, within 0.5 Q_s), not as the strongest line in +-4 Q_s.
    3. Levels: only derived levels decide.
       - Growth: unstable when the net growth rate (radiation damping is in the tracking) is above zero by
         3 standard errors, in every seed. 2e-4 /turn removed.
       - Mode coupling: mode 0 and mode -1 lines within one frequency bin, from the spectrum, in place of
         the -1.0 Q_s level.
       - sigma_delta and emittance: ratio to the wake-off run of the group above 1 + 3 seed standard
         deviations. 1.05 and 1.0 removed.
       - Analytic references (Sacherer head-tail rate, TMCI threshold, Keil-Schnell microwave criterion)
         drawn as labelled lines only, never in a verdict; each formula checked in a primary source
         before it enters the code.
    4. Run index: `code_commit` is the first job's commit (the code the run was tracked with); runs whose
       jobs recorded different commits get `code_commits_mixed` and the KNOWN_ISSUES 19 tag.
       `summarise.py` `VERSION` 10.
  - B8, benchmark (laptop, then one `tools/site.sh cc check-analysis` on the user's go):
    - B8a synthetic growth: envelope = noise floor + logistic growth, g 1e-4, 1e-3, 1e-2 /turn,
      saturation at 20 %, 50 %, 100 % of 15000 turns, 3 noise seeds. Pass: |g_fit / g - 1| < 5 % in every
      case; pure noise (no growth): g within 3 standard errors of 0.
    - B8a synthetic modes: two lines, mode 0 moving from 0 to -1.2 Q_s, mode -1 from -1 Q_s towards it,
      amplitude ratio swept 0.1 to 10. Pass: measured mode-0 shift within one frequency bin of the true one
      until the lines merge; merging detected within one N step of the true one.
    - B8a synthetic ratios: sigma_delta ratios with a known onset N and seed noise. Pass: onset found
      within one scan step.
    - B8b stored runs: the unchanged metrics (spectra, centroid amplitude, ratios) equal the v22.10
      reference code (`check-analysis`, as now). The changed ones listed old against new per run for the
      v22 TMCI and microwave groups. No verdict re-issued: R-0002 to R-0009 stay withdrawn, redone in step 10.
      One resumed run from before v23 read through `output_live.h5`.
    - B8c: count of indexed runs with mixed commits on cc, first against last commit.
  - Consequence for step 10: each scan group includes a wake-off run (one extra run per group) and at
    least 3 seeds, which fixes 2 and 3 need.
  - Approved by the user 2026-11-25, with the three proposed choices: growth verdict at 3 standard errors
    above zero in every seed; sigma_delta and emittance onset at 1 + 3 seed standard deviations; a wake-off
    run and at least 3 seeds per scan group in step 10.
  - Change of fix 1 before B8a (2026-11-25, before any benchmark run): the approved window (from e times
    the initial level to the last block before the maximum) fails on development signals (logistic
    envelope, g 3e-4 and 3e-3 /turn, not the B8a values; scratchpad `step8/dev_growth.py`): up to 88 %
    error, the window runs into the saturation bend. The window from 10 times the initial level to the
    first block at 0.1 of the maximum gives -1.8 to -3.2 % (the logistic bend). Fix 1 uses this window.
    It needs the envelope to span a factor 100; a case spanning less has no measurable growth phase and is
    out of the method's domain in B8a: listed, not scored. Without a growth phase the rate is fitted over
    the whole run and flagged, so noise-only and damped runs still give a rate and a standard error.
- B8a first run (2026-11-25, `tests/analysis/synthetic.py`, laptop): 8 failures.
  - Growth: g 1e-3 at 50 % and 100 %: 4.1 % and 2.5 % (PASS). g 1e-4 (all) and 1e-3 at 20 %: out of domain.
    g 1e-2 (all three saturation times): FAIL, no growth phase found: at 1e-2 /turn the envelope grows by e
    per 100-turn block and the window holds fewer than 4 blocks. A limit of the method (block length), not
    of the code; a change needs the user's decision. Noise only: PASS (3 seeds, phase 0, |g| < 3 errors).
  - Modes: ratio 0.1: shift PASS (0.0014 Q_s, bin 0.0033), merge FAIL (step 6, true 11); ratios 1 and 10:
    shift FAIL (0.30, 0.40 Q_s), merge FAIL (step 6). Cause: the code takes the strongest line within
    +-0.5 Q_s of the previous position, so when the modes are less than 0.5 Q_s apart a tracker jumps to the
    other mode. The approved design says the nearest line: an implementation error, fixed to the design.
  - Ratios: onsets 5e9 and 2e10 found at the true step (PASS).
- Changes after the B8a first run (approved by the user 2026-11-25, before the second run):
  - Growth: blocks of 100 turns, then of 10 turns when no growth phase of 4 blocks of 100 is found; the
    block length used is stored (`growth_phase_*`, 0 when the fit spans the whole run).
  - Modes: in each run the two strongest lines at least 5 bins apart (closer local maxima are sidelobes of
    the unwindowed spectrum) within +-0.5 Q_s of the previous positions; each mode takes the nearest. The
    modes have merged when one line is left, so the merge criterion is 5 bins (0.017 Q_s for 15000 turns at
    Q_s 0.02) instead of one bin.
- B8a second run (2026-11-25): 2 failures.
  - Growth: all in-domain cases PASS (g 1e-3: 4.1 %, 2.5 %; g 1e-2: 2.3 to 2.6 %, 10-turn blocks); noise
    only PASS.
  - Modes: mode-0 shift PASS at the three ratios (0.0014 Q_s). Merge: ratio 10 PASS (step 10, true 11);
    ratios 0.1 and 1 FAIL (no merge found). After the merge the single line keeps local maxima beyond 5 bins
    (sidelobes of the unwindowed FFT, envelope A / (pi d) at d bins), which count as a second line.
  - Ratios: PASS.
  - Proposal (for the user, before any third run): a second line counts only above twice the sidelobe
    envelope of the first at its distance, 2 A1 / (pi d) (rectangular-window bound, derived, no tuning).
  - Approved by the user 2026-11-25; implemented before the third run.
- B8a third run (2026-11-25): 0 failures. Growth as in the second run; modes: shift 0.0014 Q_s (bin
  0.0033), merge at step 10 for the three ratios against a labelled true step 11. The label is off by the
  test's rounding: linspace gives x_10 = 0.7142857... equal to 1 / 1.4 to the last digit, the lines coincide
  at step 10, and `x >= x_merge` falls one step late. Ratios PASS. B8a PASS.
- B8b preparation: `tests/analysis/check_v22.py` keeps the checks of the unchanged metrics (betatron line,
  mode-0 shift as the strongest line, centroid amplitude, waterfall, tail ratios, microwave threshold at the
  v22.10 level read from the reference tag) and reports the changed ones old against new (followed mode-0
  shift, growth rate). On cc: `tools/site.sh cc index`, `summarise` (VERSION 10), `check-analysis`, then the
  B8c count of `code_commits_mixed`; on the user's go.
- B8b result (cc, `a5265f9`, 2026-11-25; index, summarise VERSION 10, check-analysis):
  - Unchanged metrics: 0 failures, all bit-equal to v22.10 (betatron line, mode-0 shift as the strongest
    line, centroid amplitude, waterfall, sigma tail ratios, microwave threshold at 1.05), 3 RF groups.
  - Growth rate: no v22 TMCI run has a growth phase (block 0 in all 36 run-planes); the whole-run fit gives
    the highest-N runs a positive rate many standard errors above zero (e.g. 600 MHz x: 1.02e-4 +- 4.7e-6).
  - Followed mode-0 shift: equal to the strongest line in 34 of 36 values. 600 MHz y, run 2: +0.123 Q_s
    against -0.194 (strongest); 800 MHz x, last run: -0.829 against -1.044. The first is a defect: real
    spectra have broad noisy lines (reference run, mode-0 peak: local maxima at -0.009 to -0.048 Q_s at 70
    to 80 % of the maximum), above both the 5-bin rule and the sidelobe bound, so the mode -1 tracker takes
    a bump of the mode-0 peak in the first run and the assignment then flips. B8a used pure lines and did not
    cover this. No merge is found in any group. The followed shift and the merge are not usable as they are.
  - Summaries: 710 written, 135 unreadable (HDF5 'bad version number for layout message', runs of
    2026-11-25 under `fcc_ee_booster_pywit_model/xsuite_heb_v22/`, written by another HDF5 version), 70 no
    turns, 16 no output. Not part of step 8; reported.
- B8c result: 0 of 824 managed runs on cc have jobs with different commits (582 recorded a commit).
- Cause of the B8b defect (2026-11-26, exploratory, scratchpad `step8/schottky.py`): the v22 TMCI runs
  have no transverse kick (`JITTER_T=0`), so the centroid is driven by macroparticle noise. The per-bin scatter
  of a single periodogram does not fall with the record length. An unkicked beam of 20000 oscillators with
  random phases and a Gaussian tune spread of 0.01 or 0.03 Q_s, 15000 turns, 3 seeds: 1 to 9 local maxima above
  70 % of the line maximum in the unwindowed spectrum; 1 in all 6 cases in the Welch spectrum (Hann segments of
  1000 or 2000 turns, 50 % overlap; Welch 1967, doi:10.1109/TAU.1967.1161901).
- Change of fix 2 (approved by the user 2026-11-26, in place of a line width taken from the reference run):
  - Summary: Welch spectrum of the centroid `w0_x/y` (`scipy.signal.welch`, Hann, segments of
    WELCH_TURNS = 2000 turns or the whole run when shorter, 50 % overlap, constant detrend per segment), segment
    length in `nwelch`. VERSION 11. `c0_x/y` unchanged, so the unchanged metrics stay bit-equal to v22.10.
  - Mode following on `w0`: lines are local maxima of the Welch spectrum. A second line counts when it is at
    least 2 bins of the segment (2 / L, the Hann main-lobe half-width; 0.029 Q_s at Q_s 0.034) from the first and
    stands above the lowest point between the two by 3 standard errors: P2 - V > 3 r sqrt(P2^2 + V^2), r the
    relative standard error of the Welch estimate, r = sqrt((1 + 2 rho^2) / K) for K segments, rho the
    correlation of two Hann windows overlapping by half (derived, checked on white noise in B8a). The sidelobe
    bound 2 A1 / (pi d) and MERGE_BINS go (rectangular window). Merged when no second line is left.
  - B8a modes, rescored: pass when the mode-0 shift is within one Welch bin (1 / L) of the true one until the
    merge and the merge is found within one step. Cases: the pure lines as before, and broad noise-driven lines
    (each mode a sum of 2000 oscillators with random phases and a Gaussian tune spread of 0.03 Q_s about the mode
    frequency, same ratios and steps, 3 seeds). Check of r: relative standard deviation of the Welch estimate on
    white noise (15000 turns, 200 realisations) within 10 % of r.
  - B8b again on cc (`summarise --force` for VERSION 11, `check-analysis`), on the user's go: unchanged metrics
    bit-equal; followed mode-0 shift and merges listed old against new.
- B8a fourth run (2026-11-26, Welch mode following, laptop): 18 failures, all in the broad-line cases.
  - Growth, ratios: as in the third run, PASS. Welch error: measured 0.2723 against r = 0.2746 (PASS).
  - Pure lines: mode-0 shift within 0.0107 Q_s (Welch bin 0.025 Q_s), merge at step 10 (lines coincide at
    step 10, see the third run): PASS at the three ratios.
  - Broad lines: merge declared at step 9 (ratio 1, 3 seeds; ratio 0.1, seed 1) or step 8 (ratio 10, 3 seeds;
    ratio 0.1, seeds 0 and 2), against 10. True separation at step 9: 0.1 Q_s (4 Welch bins), at step 8:
    0.2 Q_s. Ratio 1, step 9: peaks about 600, valley 239 (V / P 0.4), a dip of about 2 standard errors at
    r = 0.27, below the 3 required. Ratio 10, step 8: mode 0 at 1 % of the power of mode -1, valley 97 against
    560 (V / P 0.17), on the 3 standard error limit. The lines are not resolved at 3 standard errors there:
    the line width (0.03 Q_s rms) and the scatter of 14 segments set the resolution, not 2 / L.
  - Mode-0 shift: the errors above one bin (0.10 to 0.19 Q_s) are at the steps after the early merge, where
    mode 0 takes the stronger line. Seven cases fail at exactly one bin (0.0250 against 0.0250): the test
    compares floats without a tolerance.
- Changes after the B8a fourth run (approved by the user 2026-11-26, before the fifth run):
  1. One-bin comparison with a float tolerance; the true merge step taken with the same tolerance (step 10,
     where the lines coincide; the third run's label 11 was the rounding).
  2. Merge scored as found no later than one step after the true one; the true separation at the declared
     merge is listed as the measured resolution. Mode-0 shift scored up to the declared merge when earlier.
  3. TMCI verdict on the growth rate only (growth_sig >= 3). `modes_merged` reported (not resolved at 3
     standard errors), no level in `studies/v22_tmci_{scan,seeds}.yaml`.
- B8a fifth run (2026-11-26): 0 failures. Pure lines: shift within 0.0107 Q_s, merge at the true step 10.
  Broad lines (0.03 Q_s rms, Q_s 0.02, 2000-turn segments): shift within one bin (0.025 Q_s); merge at step 9
  (true separation 0.1 Q_s; ratio 1, 3 seeds; ratio 0.1, seed 1) or step 8 (0.2 Q_s; ratio 10, 3 seeds; ratio
  0.1, seeds 0 and 2). Measured resolution of the merge: 0.1 to 0.2 Q_s for these lines. Welch error, growth,
  ratios PASS. B8a PASS.
- B8b second result (cc, `873873b`, 2026-11-26; summarise --force at VERSION 11, check-analysis):
  - Summaries: 710 written, 135 unreadable, 70 no turns, 16 no output (as before).
  - Unchanged metrics: 0 failures, bit-equal to v22.10, 3 RF groups.
  - Followed mode-0 shift: worse than the first result. At the reference run of 600 x, 650 x, 800 x and 800 y
    it reads +0.09 to +0.12 Q_s against 0 for the strongest line, and keeps that offset along the scan.
  - Cause (laptop, pulled summaries, scratchpad `step8/real.py`): the Welch maximum agrees with the strongest c0
    line in 34 of 36 runs, so the spectrum is not at fault. The second line taken is a spur at +0.09 Q_s (1 % of
    the power) and the summed-distance assignment gives it to mode 0 (0.99 + 0.09 < 0.01 + 1.09); mode -1 sits
    near -0.98 at 0.1 % of the power.
- Proposed change of the assignment (exploratory prototype, scratchpad `step8/proto.py`; for the user's
  approval):
  - The strongest line goes to the mode whose predicted position is nearer; the other mode takes the strongest
    line within +-0.5 Q_s of its own predicted position, at least 2 bins away and standing by 3 standard errors.
  - Predicted position: linear extrapolation along the scan value from the last two runs (the previous position
    for the first two runs). Nearest-previous-position fails when one mode moves fast: in B8a, pure lines,
    step 9, mode 0 moves 0.086 Q_s per step and its new line is equidistant from both previous positions.
  - Prototype on B8a modes: 0 failures (pure and broad, all ratios and seeds). On the v22 TMCI runs: runs 1 to
    5 of the scan (5e10 to 2.5e11) within one Welch bin of the strongest line in all 6 group-planes; at 3.5e11,
    600 x, 600 y, 650 y agree, 650 x (-0.709 against -0.587), 800 x (-0.854 against -1.044) and 800 y (-1.052
    against -0.909, merged) do not: two or three lines within 0.2 Q_s at 77 to 99 % of the maximum power, which
    a following rule cannot decide.
- Predicted per-mode assignment approved by the user 2026-11-26 and implemented (`8b451ed`,
  `metrics.follow_modes(runs, plane, line, scan)`; views and check_v22 pass the scan values).
- B8a sixth run (2026-11-26): 0 failures (growth, modes pure and broad, Welch error, ratios). B8a PASS.
- B8b third result (cc, `8b451ed`, check-analysis on the VERSION 11 summaries): unchanged metrics 0 failures,
  bit-equal to v22.10. Followed mode-0 shift as the prototype: within one Welch bin (0.015 Q_s) of the
  strongest line for 5e10 to 2.5e11 in all 6 group-planes; at 3.5e11 equal in 600 x, 600 y, 650 y, different
  in 650 x (-0.709 against -0.587), 800 x (-0.854 against -1.044), 800 y (-1.052 against -0.909, merged), where
  two or three lines within 0.2 Q_s carry 77 to 99 % of the maximum power. B8b PASS (design: unchanged metrics
  bit-equal; changed metrics listed). B8c PASS (0 mixed).
- Step 8 approved by the user 2026-11-26: KNOWN_ISSUES 19 fixed in `8b451ed`, tag `v23.8` (before `v23.7`: step 7 waits
  on the 2.5e10 lattice jobs).
- Short-run TMCI test, design for step 10 (approved in principle by the user 2026-11-26; details below for
  approval before any submission):
  - Question: does a kicked 2000-turn run give the same mode-0 shift and growth-rate sign as an unkicked
    15000-turn run?
  - Main configuration: one RF group of the step 10 TMCI scan, v23 code, the scan settings of step 10;
    3 intensities (below, near and above the threshold found by that group's 15000-turn scan), 3 seeds each.
    Kicked: `JITTER_T=1 JITTER_T_AMPLITUDE=0.1` (x and y offset by 0.1 sigma), 2000 turns. Reference: the
    15000-turn runs of the same group and seeds (unkicked, part of the step 10 scan; the v22 runs are not
    comparable, older wake sign and beta).
  - Metrics: followed mode-0 shift (Welch, metrics.follow_modes), growth rate and its standard error.
  - Pass: at each intensity the mode-0 shift of the kicked runs within the 3-seed spread of the reference
    (2 sqrt(var_kicked / 3 + var_ref / 3)), and the same verdict of growth_sig >= 3.
  - Cost: 2000 / 15000 = 13 % of the turns of a run.
  - Open: decoherence time of the kicked bunch, read from the kicked runs before scoring.

### Step 9: map model limits (20, rest of 21)

- Per item: include, or document the limit with its measured size. Decision per item before work.
- Item list (written 2026-11-26 from issues 20, 21 and the items carried from steps 6 and 7; code read at
  35748d5). Each line: state, measured size, proposal. Decisions are the user's.
  - 9.1 dpx at the kick point: fixed in step 3 (f57934a, v23.3). Proposal: close.
  - 9.2 "ddQ" of issue 20: it is second-order chromaticity (Q''x 726, Q''y 25), not amplitude detuning; on
    the map since E5 (step 6). Amplitude detuning is on the map (DETUNING), bounded in the E5 follow-up.
    Proposal: close; correct the issue 20 text.
  - 9.3 Quadrupolar wakes: the wake table (`_inputs/heb_wake_total.csv`) holds time, longitudinal,
    dipole_x, dipole_y only, so map and lattice both omit them. For an axisymmetric chamber the
    quadrupolar wake vanishes by symmetry (Yokoya form factors [K. Yokoya,
    Part. Accel. 41 (1993) 221, confirmed on INSPIRE 2026-12-15 (References); content not read]). Size unknown for non-round elements (bellows, BPMs). Proposal: document
    as a limit of the table, not of the map; ask K.H. Kim with the open <beta> and sign questions whether
    the components are round and whether quadrupolar terms exist.
  - 9.4 Space charge: lattice only (the map refuses it, `utilities62.py:646`), frozen at the injected
    beam (dQy -7.6e-3 at injection). The issue 20 text says map; to correct. Proposal: document; the step
    10 study designs state SC on or off, and with SC on report sigma_x sigma_y at the end over the
    injected value (the frozen kick scales with it).
  - 9.5 Wake window fixed at the first turn (`fixed_cuts`, `utilities62.py:1775`), 2.9 % of particles
    outside at 2e11 after 1500 turns. Proposal: a convergence check, not a new model: the highest N of
    the step 10 TMCI grid with the window widened by 2 at the same slice width, 3 seeds; pass if growth
    rate and mode-0 shift agree with the default within 2 sqrt(var_1 / 3 + var_2 / 3). Fail: widen by
    default.
  - 9.6 Q' = 2 map-lattice gap (step 6): y r over the lattice +0.84 m at 1e10 for one map at the kick
    point, +0.86 m for one map at ip_1, +0.15 m for 8 IP segments, +0.08 m for 16; map chromatic response
    of the opposite sign to the lattice and the solvers; cause not found. Proposal: document as a limit;
    step 10 runs at Q' != 0 on the lattice or the 16-cut map, map runs at Q' = 0 as validated in E9.
  - 9.7 Segmented map: amplitude detuning split by energy-loss share, labelled, not tested (step 6).
    Needed only if 9.6 uses the 16-cut map. Proposal: laptop check, detuning of the 16-cut map against
    lattice tracking (NAFF, small amplitudes, no RF), against `optics/detuning.py`.
  - 9.8 Damping around the local delta of the lumped loss (step 7): map stable zeta -36 um from the
    damping term at flat top (-0.163 mm in all, explained to 0.2 %), below the 0.16 mm slice-width
    threshold of step 7. Proposal: document.
  - 9.9 Mean entry delta -U0 / (2 E): tune shift -6.5e-5 per plane at Q' = 2, cancels against a wake-off
    run of the same origin (issue 20). Proposal: document; step 10 tune shifts taken against wake-off
    runs of the same origin.
  - 9.10 Kick point differs between origins (map at alfx -2.64, lattice at ip_1): initial centroid
    action 7.9 times larger on the map for the same jitter (step 6). Issue 21 lists 1.98; to reconcile.
    Proposal: jitter defined in normalised coordinates at the observation point, or the map cut at ip_1
    (`MAP_CUTS=ip_1`) for wake studies; one choice for step 10.
  - 9.11 Rest of issue 21, by state at 35748d5:
    - Fixed in v23, issue text not updated: `chromaticity=0` on the lattice (513ee30, v23.6).
    - Open: emit_s about zero, not the centroid (`utilities62.py:1946`, `:2429`); lost particles in the
      statistics (the moment sums run over all monitor rows, `:1916`, n = all particles); 511 keV kinetic
      at turn 0 (below 1e-4); PA31 V[0] 9 %; 800 MHz reference wake 1 %; table
      `NORM_EMITTANCE_Y_EXTRACTION`; `correct_trajectory` no-op (`:1453`, map line `lring`).
    - Proposal: fix emit_s centring and the lost-particle statistics (both change results on ramps and
      at high N; summarise.py rule each); remove the `correct_trajectory` call; document the rest.
- Proposals 9.1 to 9.11 approved by the user 2026-11-26. 9.10 needs one choice (jitter in normalised
  coordinates, or the map cut at ip_1); 9.7 runs only if step 10 uses the 16-cut map; 9.5 runs with the
  step 10 TMCI grid (its highest N).
- 9.11 change: moments over the particles alive at each turn (monitor state > 0), `n_alive` per turn in
  the output (`bunch/n_alive`); cross-moments combined over ranks weighted by `n_alive` (was the
  unweighted mean, exact only for equal counts); emit_s from the centred covariances; the
  `correct_trajectory` call removed. Without an aperture a particle is lost only beyond |x| or |y| =
  1 m (`XTRACK_GLOBAL_XY_LIMIT`, xtrack 0.98.12 `line.py:131`). emit_s enters no analysis metric
  (not in `summarise.SERIES`).
- B9 benchmark (written before running; laptop, unit scale):
  - B9a, no losses: map, wake on, 1e10, seed 1, 5000 particles, 256 turns, moments on, 2 MPI ranks, at
    35748d5 and at the fix. Pass: every `bunch` dataset other than emit_s and every `moments` dataset
    equal within 1 float32 ulp of the larger value (storage precision); emit_s of the fix equal to
    0.5 (sigma_z^2 / beta_s + beta_s sigma_e^2) from the same file within 1e-6 relative; `n_alive` 5000
    at every turn.
  - B9b, losses: `_compute_statistics` and `_combine_statistics` on monitor-shaped arrays with state 0
    for 30 % of the particles on one rank and 0 % on the other, from turn 10. Pass: means, sigmas,
    emittances, emit_s and mom_x / mom_y within 1e-12 relative of numpy on the alive particles pooled.
  - Instrument added before reading B9a: beta_s (twiss bets0) was not in the output, and fitting it back
    from emit_s is ill-conditioned at the matched point (0.5 % spread); 3011f940 stores it as the
    `beta_s` attribute of `bunch/emit_s`. Criterion unchanged.
  - Result (2026-11-26, laptop, 2 ranks; scratchpad `step9/b9a.py`; `tests/test_stats_losses.py`):
    - B9a PASS: all 13 `bunch` datasets and the 5 `moments` datasets bit-equal to 35748d5; emit_s within
      1.6e-7 relative of 0.5 (sigma_z^2 / beta_s + beta_s sigma_e^2), beta_s 3.945834 m; `n_alive` 5000.
      Old minus new emit_s 3.1e-7 m, of which 0.5 <z>^2 / beta_s is 3.0e-7 m.
    - B9b PASS: all quantities within 5e-15 relative, `n_alive` 8000 then 6800. The same test on 35748d5
      fails (emittances 15 %, mom_x 110 % off): it discriminates.
  - Summaries: `n_alive` series, VERSION 12; known_issues rule "21: emit_s about zero; particles lost
    beyond 1 m kept in the moments" for runs before 3011f940.
- 9.10 choice (user, 2026-11-27): jitter in normalised coordinates. Change: the transverse jitter offset
  is the coordinates of a particle at x_norm = y_norm = A (px_norm = py_norm = 0) built by the generation
  line, minus those at 0: x by A sqrt(beta eps), px by -alpha / beta times that, at the generation point
  of either origin. Was x by A std(x), px unchanged.
- B9c benchmark (written before running; laptop, unit scale):
  - Question: is the initial centroid action the same on map and lattice, A^2 eps / 2?
  - Instrument, independent of the jitter code: at turn 0 the offset d = (mean_x, mean_px) of a jitter
    run minus the run without jitter (same seed), and the bunch covariance S of x, px from the run
    without jitter; ratio = d' S^-1 d / A^2 (equals J / (A^2 eps / 2), with no optics input). Same for y.
    The generation point of the map has Hx about 1e-10 (the IBS kick point) and ip_1 has dx 2.9e-5 m, so
    S holds the betatron part only. Turn 0 needs the monitor before the first element; checked on the
    output (turn 0 means of the jitter-off run against the generated bunch).
  - Runs: map and lattice, jitter A = 0.1 and jitter off, wake off, seed 1, 1e5 particles, 2 turns, at
    2753f6d and at the fix. 8 runs.
  - Pass (fix): ratio within 1 +- 3 sqrt(2 / N) (1.3 %, the sampling error of S) on both origins and
    planes. Expected at 2753f6d: about 1 + alpha^2 on the map (7.9 in x at alfx -2.64), about 1 on the
    lattice; this measures the issue 21 figure (1.98 as written).
  - Amendment before reading any ratio (2026-11-27): the output holds sigma_x and emit_x but not the
    x-px covariance, so S comes from the 5000-particle phase-space sample at turn 0 (`phase_space`), d
    from the full-bunch means. Limit 3 sqrt(2 / 5000) = 6.0 %. The map/lattice contrast expected at
    2753f6d (about 7.9 against 1) stays far outside it.
  - Result (2026-11-27, laptop, 8 runs, scratchpad `step9c/b9c.py`), ratio map / lattice per plane:
    - 2753f6d: map x 8.080, y 2.448; lattice x 1.016, y 0.992. alpha from S at the map point -2.627 (x),
      +1.187 (y): 1 + alpha^2 = 7.903, 2.408, as expected. The issue 21 figure 1.98 was wrong.
    - Fix ab26ab4e: map x 1.027, y 1.015; lattice x 1.016, y 0.999. All within 1 +- 0.060: PASS.
  - Summaries: rule "21: transverse jitter action 8.1x (x), 2.4x (y) that of the lattice" for map runs
    with jitter_t before ab26ab4e.
- Step 9 approved by the user 2026-11-27 (journal R-0018): tag v23.9. 9.5 and 9.7 run with step 10.

### Step 10: redo

Each study designed before running (question, grid, seeds, metric, success), on the v23 tag of step 9.
Each states its effect size. On map runs, nothing below the step 7 map-lattice bounds is attributed to
physics: emit_x 1.33 %, sigma_delta 0.48 %, sigma_z 0.24 % (rung 5, 95 %, booster Z ramp).
Transverse wake studies on the map: Q' = 0 and Q' = 2 both allowed from v23.9.1 (KNOWN_ISSUES 36 fix A1, R-0025:
lattice - map beta_eff y -0.006 m at Q' = 2, +0.016 m at Q' = 0). Before v23.9.1 the map stayed at Q' = 0 (Q' = 2
test failed in y by 0.048 m, `## Q' = 2 test` below).
1. IBS ramp sweep, both cycles, IBS 0/1 (replaces the v22.37 sweep).
2. Microwave scan and seeds, 600/650/800 MHz (R-0002, R-0008).
3. TMCI scan and seeds (R-0003 to R-0007, R-0009).
4. Ramp re-run of the journal plan.
5. GPU port and its CPU/GPU statistical validation.

Study 1 design (2026-12-12, written before any run; proposed, to approve). Replaces the v22 design
(V22_PLAN.md "IBS emittance growth through the Z cycle", revision 2026-11-09).
- Question: from which N, and when in the cycle, does IBS raise the emittances above the SR-only beam, on
  the V26.1 cycle and on the overshoot cycle?
- Physics: SR (quantum) and IBS (Nagaitsev, kick at minimum Hx), vertical coupling from the table (step 2).
  Wake, damper, space charge, jitter off.
- Runs: origin map, v23 HEAD, CHROMA=1, matched bunch, 200000 particles, `cycle_Z_v261_hold4s` (25286 turns)
  and `cycle_Z_overshoot_no_wigglers_v261c_hold4s` (25261 turns), seeds 1 to 3. IBS on at N 5e9, 1e10,
  2.5e10, 5e10, 1e11, 2e11 (36 jobs); SR only once per cycle and seed (6 jobs): without wake or IBS the
  run does not depend on N. 42 jobs. Changes from v22: matched bunch (step 7 validated it, KI 23), one
  SR-only run per cycle and seed in place of six. Matched bunch and both cycles: user decision 2026-12-12.
- Cost: v22 pilot 1.5 to 1.7 h on 4 x 8 cores with IBS, set by the serial kick; about 36 x 1.7 x 32 = 2000
  core-hours plus the SR-only runs. Pilot first at HEAD (IBS 0 / 1, 2.5e10, seed 1, V26.1 cycle) to
  measure the time; requests 1.5 times the pilot.
- Metric: per seed, IBS run / SR-only run of the same cycle and seed, turn by turn, for emit_x, emit_y,
  sigma_delta, sigma_z; 3-seed mean and spread. Read at the end of the unheld cycle and along the hold.
- Level: emit_x ratio 1.10, an analysis convention (labelled, not physics); first turn the seed-mean ratio
  passes it, per N and cycle, with the spread of the per-seed crossings. Full curves reported. If no N
  reaches it, or the lowest N already does, the grid extends (user decision).
- Effect size: design estimate (moment model with the xsuite Nagaitsev rates) emit_x / SR at the cycle end
  1.04 to 1.73 (V26.1), 1.02 to 1.45 (overshoot). A ratio within 1.33 % of 1 (emit_x; 0.48 % sigma_delta,
  0.24 % sigma_z) is reported as not resolved on the map.
- Map for IBS on a ramp: not benchmarked against the lattice. Map and lattice use the same kick element,
  with the lattice Twiss, coefficients updated every turn at the bunch energy (`ibs_kicks.py`,
  `_set_ibs`); step 3 benchmarked it at 20 GeV, step 7 the ramp without IBS. No named mechanism predicts a
  different IBS response on the map beyond the beam difference that step 7 bounds. Lattice check all the
  same (user decision 2026-12-12), written before the runs: V26.1 cycle, IBS on, 1e11, 20000 particles,
  lattice seeds 1 to 3, map seeds 1 to 12 (as rung 5; `submit_ibs_ramp.sh lat`), about 12000 lattice
  core-hours. Flat top = last 3307 turns, one mean per run; lattice - map by Welch, 95 %: the interval
  holds 0 for emit_x, emit_y, sigma_delta, sigma_z (pass); half-widths reported. A fail stops the map
  sweep reading at 1e11 and above until explained. Smoke first (`lat_smoke`, 4 turns per origin).
- Limit: step 7 bounds come from the V26.1 cycle. The overshoot cycle (energy above 45.6 GeV, then down) is
  not benchmarked map against lattice; its results carry that limit.
- Success: crossing N and turn with seed spread, both cycles; curves at every N.
- Submitted 2026-12-12 (user go 2026-12-12). Smoke 3476050-51 pass (ramp, matched bunch, quantum, IBS
  kick on the map). Pilot 3476048-49 at 3c6ce2d: SR only 32 min, IBS 2 h 12 min, 18.3 GB, no losses; map
  wall time 03:30:00 (89968ee). Scan CRIANN 3476301 to 3476342 (jp-2260bf). Lattice check 3476102 to
  3476116 (jp-29ae61), running.
- Result 2026-12-12 (scan, journal R-0021; `s10/scan/`: s1.py, s1.log, s1.png, s1_abs.png): 42 of 42
  completed, 200000 of 200000 alive on every run. First turn of the seed-mean emit_x ratio at 1.10
  (V26.1 / overshoot): 2e11 1909 / 1898, 1e11 3218 / 3212, 5e10 5021 / 4980, 2.5e10 7255 / 7227 (seed
  spread 21 to 101 turns), all on the 20 GeV plateau; 1e10 16353 / 15266, in the hold (V26.1 seed 1 at
  10782, on the peak before the flat top); 5e9 never (max 1.086 / 1.090). The grid brackets the level: no
  extension. emit_x ratio at the unheld cycle end 1.038 to 1.674 (V26.1), 1.019 to 1.426 (overshoot),
  inside the design estimate. Hold end: emit_x +8.5 to +116 % (V26.1), +9.0 to +121 % (overshoot);
  sigma_delta and sigma_z +5.0 to +57 %; emit_y at most +0.6 %; seed sd at most 0.6 %, all above the
  step 7 bounds. Reported: the ratio peaks before the flat top, dips there and rises along the hold to
  equilibrium; absolute curves consistent with ramp damping toward a common value, then relaxation to
  each equilibrium at 45.6 GeV (not tested). 1e11 and 2e11 provisional until the lattice check passes;
  overshoot rows carry the limit above.
- 2026-12-13: SR-only map against the moment model (v22 pre-sweep check, reported; bench_coupling_compare.py unchanged): emit_x windows / model 0.9932 to 1.0060 (limit 1 +- 0.0089), emit_y windows within 0.0069, flat-top emit_y / target 1.0025 +- 0.0019 (V26.1), 1.0011 +- 0.0019 (overshoot), sigma_delta / Twiss within its limit 1 +- 0.0041 on every seed: PASS on both cycles (srcheck/: srcheck.log, srplot.txt, srcheck.png).
- Lattice check result 2026-12-14 (`s10/lat/`: latcheck.py, latcheck.log, latcheck.png): 15 of 15 completed,
  lattice 33 h 43 to 37 h 20, map 1 h 52, 20000 of 20000 alive. Flat top, lattice - map, Welch 95 %: emit_x
  +0.23 % [-0.73, +1.18], emit_y -0.32 % [-2.05, +1.40] hold 0; sigma_delta +0.25 % [+0.06, +0.44], sigma_z +0.25 %
  [+0.05, +0.45] exclude 0: FAIL as written. The 1e11 and 2e11 rows of R-0021 are suspended until explained.
  Diagnostics (after the result, exploratory; latdiag.py, latdiag.log, latdiag.png): same bunch at turn 0 (1.3e-5);
  paired seeds 1-3 +0.30, +0.13, +0.44 % (p about 0.08); gap +0.1 to +0.3 % in 1000-turn windows from about turn
  3000, no step at the ramp or flat top; lattice seed sd 0.10 % against map 0.18 %. Inside the step 7 sigma_delta
  bound (0.48 %), at the sigma_z bound (0.24 %). Rivals: H1 a map-lattice SR offset present without IBS (rung 5,
  wake and no IBS, +0.06 % [-0.35, +0.48], does not exclude it); H2 IBS acts differently on the two origins (KNOWN_ISSUES
  36 at the kick point); H3 seed noise.
- Option 1 (user, 2026-12-14, on CRIANN): size of KNOWN_ISSUES 36 at the IBS kick point (`s10/opt1/ibs_kick_optics.py`):
  beta, alpha, D against delta at the kick point, predicted map error on the transverse IBS heating and on
  sigma_delta.
  Result (CRIANN 3493622, `s10/opt1/ibs_kick_optics.log`; labels in the log read map vs lattice, values are
  lattice / map - 1): kick point beta 64.81 / 31.31 m, d2 beta / d delta2 -1.76e5 (x), -2.96e4 (y). Lattice
  transverse IBS heating below the map by 8.8e-4 (x), 3.0e-4 (y) at 20 GeV, 3.7e-4, 1.4e-4 at the flat top; D(delta)
  - D(0) rms 3e-5 to 8e-5 m. sigma_delta changes through the rates at most at that order, with the lattice lower:
  about -0.04 % against the measured +0.25 %. H2 by this mechanism excluded (opposite sign, 7 times smaller).
- Option 2 submitted 2026-12-14 at a86d1f7: CRIANN 3493655 to 3493669 (jp-4edec7; submit.txt).
- Option 2 (user go 2026-12-14), written before the runs: `submit_ibs_ramp.sh lat_sr`, the lattice check with IBS off
  (lattice seeds 1-3, map seeds 1-12, 20000 particles, V26.1 cycle, all else equal), at the code of the check (no
  physics change since 3c6ce2d). No smoke: same path as `lat` (smoke 3476050-51) with IBS off, which the map scan and
  the rung 5 lattice ran. Cost about 3 x 112 x 37 = 12400 lattice core-hours, map about 25.
  - C1, reported: SR-only flat-top lattice - map, Welch 95 %, emit_x, emit_y, sigma_delta, sigma_z.
  - C2, decides: the study 1 metric per origin, per seed IBS / SR of the flat-top means (lattice seeds 1-3 with
    3476102, 104, 106; map seeds 1-12 with 3476103, 105, 107 to 116), lattice - map by Welch 95 % for the four
    quantities. All hold 0: IBS acts alike on both origins, the check gap is an SR-level offset that cancels in the
    study 1 ratios, the 1e11 and 2e11 rows are confirmed and the offset recorded with C1. Any excludes 0: the rows
    stay suspended and the IBS-specific cause is investigated.
- Option 2 result 2026-12-15 (CRIANN 3493655 to 3493669, 15 of 15 completed, lattice 34 h 39 max, 20000 of 20000 alive;
  `s10/opt2/`: opt2.py, opt2.log, opt2.png). Flat top, last 3307 turns, Welch 95 %, lattice - map:
  - C1 (SR only, reported): emit_x -0.380 % [-0.745, -0.015] excludes 0; emit_y -0.190 % [-0.668, +0.289],
    sigma_delta +0.023 % [-0.410, +0.456], sigma_z +0.024 % [-0.410, +0.457] hold 0.
  - C2 (IBS / SR per seed): emit_x +0.606 % [-0.023, +1.236], emit_y -0.134 % [-2.368, +2.100], sigma_delta
    +0.223 % [-0.104, +0.551], sigma_z +0.222 % [-0.096, +0.541]: all hold 0. PASS as written: the 1e11 and 2e11
    rows of R-0021 confirmed by the rule written before the runs.
  - Reported, against the reading attached to C2: the SR-only gap in sigma_delta and sigma_z is +0.02 %, so the
    +0.25 % of the IBS check is not an SR-level offset; the point estimate of C2 (+0.22 %) carries almost all of
    it. C2 holds 0 because its interval (half-width 0.33 %, 3 lattice seeds) is wider than the gap. The test
    does not resolve an IBS-specific gap of this size; it bounds it below 0.55 % in sigma_delta (upper limit).
  - Instrument note: the bunch series are float32; the Welch degrees of freedom underflow for emittances unless
    cast to float64 (first pass gave NaN intervals for emit_x, emit_y; opt2.py casts).
- Option 2 was underpowered for H2 against H3 (half-width 0.33 % against a 0.22 % point); the R-0023 seed spread
  showed it before the runs. Not computed then.
- Option 3, IBS amplification (approved by the user 2026-12-15), written before any run. With wake, damper and
  space charge off, N acts only through IBS: raising N scales the IBS contribution and nothing else.
  - Question: does the lattice - map gap in the IBS response grow with the IBS contribution (H2), or stay at the
    SR-only level (H1, C1 +0.02 %) / noise (H3)?
  - Runs: 20 GeV fixed (MODE=z, injection), matched bunch, 20000 particles, 8000 turns, current code, as step 3
    (`submit_tmci.sh` ORIGIN, WAKE=0, DAMPER=0, CHROMA=1, BUNCH=matched, MOMENTS=0, COMPUTE_TUNES=0). Arms SR only
    (IBS=0) and IBS at N 4e11; map seeds 1 to 12, lattice seeds 1 to 5, the same seeds per arm.
  - Map first (pilot gate): R(4e11) = IBS / SR of sigma_delta on the map, mean of turns 7800 to 7999, seeds 1 to 3;
    losses. If R - 1 < 1 the lattice arm lacks power (predicted gap below 0.55 %): reported, no lattice runs.
  - Metric: per seed IBS / SR of sigma_delta, sigma_z, emit_x (mean of turns 7800 to 7999, as step 3); lattice -
    map by Welch 95 %, % of the map ratio. Power: lattice ratio seed sd about 0.17 % (R-0026), half-width about
    0.25 % with 5 seeds.
  - Reading: sigma_delta interval excludes 0 with the sign of R-0026 (+): H2 supported, the IBS response differs
    between origins, size given per unit (R - 1). Holds 0: H2 at the R-0026 size excluded when the predicted gap
    0.22 % x (R(4e11) - 1) / 0.39 lies outside the interval; the IBS-specific gap at 1e11 bounded by the interval
    scaled by 0.39 / (R(4e11) - 1). Excludes 0 with the opposite sign: reported, a new question.
  - SR-only lattice - map reported (C1 at 20 GeV).
  - Cost: lattice about 13 h on 4 x 28 (step 3, CC), 10 runs, about 14500 core-hours; map 24 runs, 4 x 2, 2 h limit.
  - Map runs 2026-12-15: CRIANN 3523210 to 3523233 (jp-d99ef9), 24 of 24 completed, 8000 turns, no losses
    (`s10/opt3/gate.py`, gate.log). R(4e11) = IBS / SR, mean of turns 7800 to 7999, 12 seeds: sigma_delta
    1.6897 +- 0.0055 (sd 0.33 %), sigma_z 1.6908 +- 0.0056, emit_x 1.9890 +- 0.0125. Seeds 1 to 3: sigma_delta
    R - 1 = 0.693 < 1: gate not met, no lattice runs (as written). Predicted H2 gap 0.22 % x 0.693 / 0.39 = 0.39 %;
    with the map ratio sd 0.33 % (not the 0.17 % assumed from R-0026) 5 lattice seeds give a half-width of about
    0.44 %. Option 3 as designed cannot separate H2 from H3. User decision on the next step.
  - User 2026-12-16: no 1e12 campaign and no stop; understand the gap at low cost first. Design to propose.
- Low-cost design for the check gap (approved by the user 2026-12-16), written before any run. No tracking, no
  lattice runs. Both origins use the same IBS kick from the lattice Twiss (`_set_ibs`, `ibs_kicks.py`), so H2
  must come from how each origin responds to that kick.
  - Test 1, envelope solve: the equilibrium Sigma = M Sigma M^T + D_SR + D_IBS(Sigma), iterated to a fixed point.
    Lattice origin: one-turn matrix and SR noise of the lattice as the code builds it. Map origin: the map's own
    one-turn Jacobian and noise. D_IBS: the code's Nagaitsev rates at the kick point, with the
    dispersion-preserving delta kick. Points: 20 GeV and the V26.1 flat top, N 1e11 and 4e11.
  - Instrument gate, before any reading: the map envelope gives the tracked map R(4e11) of sigma_delta at 20 GeV
    (1.6897 +- 0.0055, option 3) and each origin's tracked SR-only sigma_delta (C1) within 1 %. A fail stops the
    reading and is reported.
  - Reading, flat top 1e11, lattice - map in sigma_delta: inside the measured [+0.06, +0.44] % (R-0023): H2
    supported through linear optics and damping; the term is named by swapping M, D_SR and D_IBS between
    origins one at a time. Below 0.02 % in size: linear H2 excluded; what remains is nonlinear (chromatic, RF
    curvature) or H3. Anything else: reported, not resolved. 4e11 and 20 GeV reported for scaling.
  - Test 2, re-read of existing runs (exploratory, labelled): lattice check 3476102 to 3476116 and option 2
    3493655 to 3493669. Per 1000-turn window along the cycle, the lattice - map sigma_delta gap against the IBS
    contribution (IBS-on / SR-only map ratio in the same window); per seed, the emit_x gap against the
    sigma_delta gap. H2 predicts a gap that follows the IBS contribution; H3 a gap with no relation to it. No
    verdict from test 2 alone.
  - Next: lattice runs only if a test points to H1 or H2, designed against that prediction.
  - Cost: laptop or one CRIANN debug job.
  - Method changes, made before any envelope result: at 20 GeV the longitudinal damping time is 7620 turns, so
    the option 3 window (turns 7800 to 7999) is not an equilibrium; the envelope there is stepped turn by turn
    from the run's own initial bunch (seed 1), and the flat top uses the fixed point. Instrument fixes, no
    criterion changed: element copies on a CPU context (radiation Twiss), the map closed orbit by
    `find_closed_orbit`, the kick Twiss check between origins at rtol 1e-8 (agreement 2e-10). Cost: 12 CRIANN
    `2tcourt` jobs, 8 of them failed (7 on the instrument errors above, 3532115 at the 4e11 fixed point after the 1e11
    reading). Scripts: CRIANN `~/fccee/scratch/v23_analysis/s10/env/` (`envelope.py`, `gate_env.py`,
    `swap.py`).
  - Test 1 result (2026-12-16, CRIANN 3530783, 3530988, 3532115). Gate passed: map R(4e11) of sigma_delta
    envelope / tracked - 1 = +0.29 +- 0.10 % (12 seeds); SR-only flat top +0.059 % lattice (3 seeds), +0.062 %
    map (12 seeds). Reading, flat top 1e11: lattice - map sigma_delta +0.0600 % at the kick point, +0.0594 % at
    the line start. Swaps alone: M +0.016 %, D_SR +0.003 %, D_IBS +0.041 %. The written rule gives "H2
    supported" at the fourth digit, frame dependent; recorded instead (user, 2026-12-17): linear gap +0.06 %,
    two thirds from the rank-count bias of the IBS line density (KNOWN_ISSUES 38); linear physics (M plus D_SR)
    +0.02 %, at the exclusion size; +0.19 % of the measured +0.25 % unexplained by the linear envelope
    (nonlinear or H3).
  - Scaling (2026-12-17, CC 466106 to 466109; CRIANN unreachable; flat-top configs rebuilt by
    `run_simulation.build_config` from the `submit_ibs_ramp.sh lat` arguments, gate part 2 not re-read). The
    rerun reproduces 3532115: SR-only envelopes identical to 7 digits, IBS fixed points within 2e-7. Flat top
    4e11 (2000 steps allowed): lattice - map +0.067 %; swaps alone M +0.014 %, D_SR +0.004 %, D_IBS +0.049 %.
    20 GeV (t = 0): the map fixed point does not converge (relative step stays at 1.0 from step 10 to 2000);
    the lattice job did not run (dependency). Not read.
  - 20 GeV, method change (user go 2026-12-17, written before the runs): no fixed point; each origin stepped
    turn by turn over the cycle's 20 GeV plateau (turns 0 to 9260, energy and voltage constant), from its own
    initial bunch (seed 1, as the lattice check), SR only and IBS at N 1e11 and 4e11. Reported, no verdict:
    lattice - map sigma_delta per turn and at the plateau end (turns 9061 to 9260), and the IBS / SR ratio of
    each origin. Cost: 2 CC jobs.
  - 20 GeV result (CC 467066, 467067, 1 h 11 and 1 h 25; `compare20.py`, `compare20.png`): sigma_delta damps
    from 1.0208e-3 at turn 0 (lattice - map +0.001 %) and is still moving at the plateau end. Lattice - map at
    turns 9061 to 9260: SR only +0.025 % (growing linearly over the plateau), IBS 1e11 +0.041 %, IBS 4e11
    +0.045 %. IBS / SR: 1e11 lattice 1.40066, map 1.40044; 4e11 1.84476, 1.84439.
  - Test 2, scope while CRIANN is unreachable (2026-12-17, written before the read): the 15 lattice check files
    are on the laptop (scratchpad `s10/lat/raw`); option 2 (SR only) is not, here or on CC, and the scan folders
    hold no data. Run now: the lattice - map sigma_delta gap per 1000-turn window along the cycle (Welch 95 %,
    3 lattice and 12 map seeds), with the cycle energy, and per seed (1 to 3, paired) the flat-top emit_x gap
    against the sigma_delta gap. The IBS-contribution axis (IBS / SR map ratio per window) waits for option 2.
    Exploratory, no verdict.
  - Test 2 result (2026-12-17, scratchpad `s10/test2/`: test2.py, test2.log, test2.png). Lattice - map
    sigma_delta per window: -0.13 to +0.26 % on the 20 GeV plateau and the ramp, -0.17 to +0.36 % on the
    flat top; 22 of 25 Welch intervals hold 0 (two exclude it above, at turns 22000 to 23999, one below, at
    20000 to 20999). Windows overlap in time constant (7620 turns at 20 GeV), so they are not independent.
    The gap has no visible step with the IBS-heavy phases; the 20 GeV plateau end reads +0.19 % [-0.08,
    +0.45] against +0.04 % from the envelope. Per seed, flat top: sigma_delta +0.30, +0.13, +0.44 %; emit_x
    +0.51, -0.11, -0.08 % (map seed sd 0.18 % and 0.45 %): the emit_x gap does not follow the sigma_delta gap.
  - Test 2, IBS-contribution axis (2026-12-17, the CC reruns of option 2's SR-only map runs, 470646 to
    470657; they reproduce option 2's flat-top map sigma_delta, 3.759776e-4 against 3.759774e-4, 12 seeds;
    `s10/test2/`: test2_full.log, test2_full.png). Map IBS / SR - 1 of sigma_delta per window: 0.009 at turn 0,
    0.35 at the plateau end, 0.48 on the ramp, 0.17 after it, 0.39 on the flat top. Correlation of the window
    gap with it: +0.59 (25 windows, not independent; time confounds on the plateau). Where the contribution
    falls after the ramp (turns 11000 to 12999) the gap falls to -0.003 and +0.06 %, then rises with it. At
    the saturated flat top (0.39) the gap scatters from -0.17 to +0.36 %. Exploratory: an association
    consistent with H2 beyond the linear envelope (least-squares slope 0.54 % per unit, intercept -0.04 %;
    linear envelope 0.15 % per unit, 0.05 % without the rank-count bias), not
    separated from H3 with 3 lattice seeds. No verdict.
- Check gap closed (user, 2026-12-18) as a documented limit: lattice - map sigma_delta and sigma_z at the
  flat top, IBS at 1e11, +0.25 % [+0.06, +0.44], below the step 7 bounds (0.48 %, 0.24 % at the bound); the
  IBS-specific part bounded below 0.55 % in sigma_delta (option 2 C2). Linear envelope +0.02 % (test 1, without
  the rank-count bias); the rest associated with the IBS contribution (test 2), not separated from seed noise.
  Map IBS results at 1e11 and above carry this limit. Separating H2 from H3 needs more lattice seeds (about 37 h
  of lattice per seed); not run.
- Rerun of the map scan at v23.9.2 (user, 2026-12-18), written before the runs. R-0021 was tracked before the
  KNOWN_ISSUES 38 fix (4 ranks, 50000 particles per rank).
  - Spec: the scan as above (`submit_ibs_ramp.sh scan`, 42 jobs, same cycles, N, seeds, 200000 particles,
    4 x 8), code v23.9.2. Site CC (CRIANN unreachable since 2026-12-17); same image lock.
  - Metric, level and success as the scan. Reported: per N and cycle, crossing turn and end-of-cycle emit_x,
    sigma_delta, sigma_z ratios, v23.9.2 - R-0021, against the seed spread. No threshold on the difference:
    the rerun replaces R-0021 whatever it gives.
  - First submission (CC 524342 to 524385) cancelled after 10 to 20 minutes, with the study 2 convergence
    runs: the CC clone moved on while they ran, and a resume refuses a code commit other than the run's
    first job. Resubmitted at one commit, wall time 10 h (CC speed not measured; CRIANN pilot 2 h 12), so no
    run resumes; no deploy to the CC v23 clone until they end. Cancelled run folders in
    `/sps/m4cast/FCCee/scratch/v23_analysis/cancelled_20261218/`.
  - Submitted 2026-12-18 at 9f53ff3: CC 524537 to 524593 (42 jobs, jp-44652c), wall 10 h.
  - Result 2026-12-18 (journal R-0028; CC `/sps/m4cast/FCCee/scratch/v23_analysis/s10/scan2/`: s1.py,
    s1.log, s1_rerun.png): 42 of 42 completed at 9f53ff3 (v23.9.2-7), 200000 alive on every run, 14 min
    to 3 h 22. Crossing of the seed-mean emit_x ratio at 1.10, rerun - R-0021 (V26.1 / overshoot): 2e11
    0 / +1, 1e11 +2 / +2, 5e10 +4 / +1, 2.5e10 +11 / +1, 1e10 +1 / 0 turns; seed spread of the crossing
    22 to 75 turns (V26.1 1e10: 5587, seed 1 crosses on the peak before the flat top, as in R-0021); 5e9
    never (max 1.086 / 1.090, as R-0021). Unheld end emit_x 1.038 to 1.674 (V26.1), 1.019 to 1.426
    (overshoot); hold end emit_x +8.5 to +116 % / +9.0 to +121 %, sigma_delta and sigma_z +5.0 to +57 %,
    emit_y at most +0.6 %, seed sd at most 0.6 %: the R-0021 values. Differences are inside the seed
    spread at every N. R-0021 per-turn data are on CRIANN (unreachable); the comparison uses the R-0021
    journal values. Consistent with the KNOWN_ISSUES 38 size at 50000 particles per rank (about 0.1 %).

KNOWN_ISSUES 38 fix (design 2026-12-17, written before any code change; approved 2026-12-18, v23.9.2)
- Fix: in `_BunchState` (`_classes/ibs_kicks.py`), the line density and the moments behind the coefficients
  from the whole bunch. zeta min and max by allreduce (MIN, MAX), the 50-bin histogram counts by allreduce
  (SUM), normalised by the total count; each rank interpolates its particles on the common density, as
  xfields does (`line_density` replaced in the kick's `track`, as the generator is now). Bunch length,
  sigma_delta, emittances and sigma_px, sigma_py from summed first and second moments (allreduce). One rank:
  unchanged code path.
- Benchmark 1, exact (decides): one fixed 20000-particle bunch, tracked one turn through the kick on 1 rank
  and split over 4 ranks (same particles; the random draws are not compared). Pass: kick coefficients and
  per-particle line density equal to 1e-12 relative; before the fix they differ (measured, reported).
- Benchmark 2, tracking: option 3 setup (map, 20 GeV, 4e11, 20000 particles, 8000 turns), seeds 1 to 12, on 1
  rank and on 4 ranks with the fix. Pass: R(4e11) of sigma_delta, 1 rank - 4 ranks, Welch 95 % holds 0; the
  4-rank value against the option 3 runs (3523210 to 3523233) reported.
- Benchmark 3, envelope: `envelope.py` with the reduced bias on both origins; the D_IBS swap goes to 0 by
  construction and the flat-top 1e11 linear gap reads M plus D_SR (+0.019 % today). Reported.
- Not fixed: the bias with the total particle count (xfields binning between the extreme particles):
  0.99937 at 20000, closer to 1 with more. Runs compared at equal total count share it. Reported upstream to
  xfields only on user decision.
- Past runs: not rerun; the rank-count bias (0.27 % in IBS diffusion, 4 against 1 rank at 20000) stands as a
  stated systematic on lattice - map comparisons (R-0023, options 2 and 3).
- Cost: benchmark 1 one CC test job; benchmark 2 24 map jobs, wall time from the option 3 runs (sacct, CRIANN).
- Approved by the user 2026-12-17. Fix 227eaab. Benchmark 1, laptop (xfields 0.25.8, mpiexec -n 4, 20000
  particles): coefficients 2.2e-16, line density 0 (before the fix 6.8e-2 and 2.9, the latter at the tails):
  pass; CC image (470622, 227eaab): the same numbers, pass. Benchmark 2 change before the runs: option 3's SR arms are on CRIANN
  (unreachable), so both arms run at both rank counts on CC, 48 jobs (12 seeds x SR, IBS x 1 rank 8 threads,
  4 ranks 2 threads), R per seed within each rank count.
- Test 2 input rerun on CC (user, 2026-12-17, CRIANN down): option 2's 12 SR-only map runs with the same
  arguments and seeds (`submit_ramp.sh`, map, V26.1 hold cycle, 20000 particles, 1e11); no IBS kick in them,
  so the fix does not enter.
- Benchmark 2 result (CC 470658 to 470705, 48 of 48 completed, 8000 turns, no losses; scratchpad `s10/ki38/`:
  bench2.py, bench2.log, bench2.png). R(4e11) of sigma_delta: 1 rank 1.6863 (sd 0.0046), 4 ranks 1.6885 (sd
  0.0057); 1 - 4 = -0.0022 [-0.0066, +0.0022]: PASS. sigma_z -0.0022 [-0.0066, +0.0022]; emit_x +0.0025
  [-0.0087, +0.0138]. 4 ranks with the fix - option 3 (old code, 4 ranks): -0.0012 (se 0.0016 each). The
  rank-count bias predicted at about 0.0015 in R is below this benchmark's resolution; benchmark 1 decides.
- Benchmark 3, from the test 1 swaps (no new run): with the same bias on both origins the D_IBS swap is 0 and
  the flat-top linear gap is the LLP value, +0.019 % at 1e11, +0.018 % at 4e11.
- All three benchmarks pass. Approved by the user 2026-12-18: tag v23.9.2.

Study 2 design (2026-12-15, written before any run; approved by the user 2026-12-15). Q' choice C (user, 2026-12-15).
Replaces the v22 microwave scan (`submit_rf_campaign.sh mw`, R-0002, R-0008, withdrawn by R-0010).
- Question: at which bunch intensity does the longitudinal microwave instability set in at 20 GeV for
  RF 600, 650 and 800 MHz, at the production chromaticity; and does Q' move that intensity (800 MHz)?
- Physics: all wake columns (tables `_inputs/wake_scaled/heb_wake_rf800_ref.csv`, `heb_wake_rf650_same_gradient.csv`,
  `heb_wake_rf600_same_gradient.csv`, the v22 variant; <beta> from `wake_table.py`), SR with quantum excitation,
  IBS, damper, space charge, jitter off. 20 GeV fixed (MODE=z), V 64.25 MV, matched bunch at the sigma_z of
  `rf_scaling.operating_points` (3.943 / 4.374 / 4.553 mm at 800 / 650 / 600 MHz).
- Runs: origin map, v23.9.1, 1e6 particles, 500 wake slices, 10000 turns (as v22; convergence below).
  - Main grid, CHROMA=1 (Q' 2), the three frequencies: N 0 (wake off, the reference of the group, step 8),
    5e9, 1e10, 2e10, 2.5e10, 2.75e10, 3e10, 3.25e10, 3.5e10, 4e10, 5e10; seeds 1 to 3. 3 x 11 x 3 = 99 jobs.
    Finer near 2.5e10 to 3.5e10, where the withdrawn v22 values sat; the grid is fixed now, before any v23
    result.
  - Q' arm, CHROMA=0 (Q' 0, Q'' kept), 800 MHz, the same N and seeds: 33 jobs.
  - Convergence (before the scan, 800 MHz, N 3e10, seed 1): particles 2.5e5, 1e6, 4e6 at 500 slices; slices
    250, 500, 1000 at 1e6; turns: the 1e6 / 500 run taken to 20000. Pass: the sigma_delta ratio below at
    1e6 particles, 500 slices, 10000 turns differs from the 4e6, the 1000-slice and the 20000-turn values by
    less than the 3-seed std of the wake-off runs (the 800 MHz wake-off runs of the main grid, seeds 1 to 3,
    run with the convergence set). A fail changes the run settings before the scan (new
    design line). Needs `WAKE_SLICES` in `submit_tmci.sh`.
- Metric (step 8, approved 2026-11-25): sigma_delta of each run over the wake-off run of the same group and
  seed, mean over the last 20 % of turns. Onset level per group: 1 + max(3 seed std of the wake-off runs'
  last-20 % sigma_delta, 0.48 %), the second term the step 7 map-lattice bound for sigma_delta (nothing below
  it is attributed to physics on the map). Threshold N_th: per seed, first upward crossing of the onset
  level, interpolated in log N; reported as seed mean and std. sigma_z ratio and emit_x reported.
- Success (the scan answers the question): in each group the onset is crossed between two grid points in
  every seed, and the wake-off runs hold sigma_delta within 0.41 % of Twiss (step 2 / study 1 instrument).
  A group without a crossing reports "above 5e10" or "below 5e9", not a threshold.
- Q' effect: N_th(Q' 0) - N_th(Q' 2) at 800 MHz with 2 combined seed std. Resolved when it exceeds that; a
  resolved shift above the seed spread opens option D (both Q' on all frequencies) as a new analysis.
- Frequency effect: N_th differences between frequencies with 2 combined seed std; reported, no verdict.
- Not in scope, stated: the lattice (map only; a lattice check near the 800 MHz threshold is a separate
  decision after the map result, as in study 1); IBS (it raises sigma_delta in this N range, R-0021; a
  joint scan would be a new analysis); the same_count wake variant.
- Cost: from the convergence runs (measured wall time per run), stated before the scan is submitted; v22 ran
  the same size on CC. CRIANN, map jobs (1 x 4).
- Spec changes before any run (2026-12-18): code v23.9.2 in place of v23.9.1 (KNOWN_ISSUES 38 touches the IBS
  kick only; IBS is off here, no physics change); site CC, 4 x 8 cores as the v22 microwave runs (CRIANN
  unreachable). Convergence runs (8 jobs), 800 MHz: N 3e10 seed 1 at 2.5e5 / 500, 1e6 / 500 (20000 turns),
  4e6 / 500, 1e6 / 250, 1e6 / 1000; wake off (N 3e10 entered, no effect with wake, IBS and space charge off),
  1e6, seeds 1 to 3, 20000 turns. The 10000-turn values are read from the first 10000 turns (same seed, same
  stream); the wake-off runs are the 800 MHz N 0 runs of the main grid.
  Submitted 2026-12-18 at 9f53ff3: CC 524594 to 524601 (jp-94fc69), wall 3 days, 4e6 run at 150G (CC QOS
  limit). `submit_microwave.sh` (conv, scan).
  - 524594 (2.5e5) completed, 29 GB peak. The other 7 were killed out of memory after 7 to 8 minutes: 48G
    for 1e6 (peak above 50 GB; v22 runs at 1e6, 10000 turns: 42 GB median, 100 GB max, 0.6 h), 150G for
    4e6. Run folders in `/sps/m4cast/FCCee/scratch/v23_analysis/oom_20261218/`. The six 1e6 runs resubmitted
    at the same commit with 120G: CC 529981 to 529983, 529986 to 529988.
  - Chunk size (laptop, map, 20000 particles, 200 turns, seed 1): chunk 100 and 25 give 24 of 24 output
    datasets bit-identical, peak 3.7 and 4.1 GB: physics-neutral, no memory gain. Peak at 5000 and 80000
    particles (1 rank, 100 turns): 3.91 and 4.85 GB, 12.5 kB per particle on one rank. On CC (4 ranks) the
    1e6 run needs more than 50 GB, so 4e6 needs more than about 130 GB, above what the normal QOS of
    m4cast accepts (150G accepted, 160G refused; `nomemlimit` QOS not granted). 4e6 point: user decision.
  - Convergence runs read (2026-12-18). All six 1e6 runs completed at 120G: peak 79 to 96 GiB, wall
    25 to 74 min. Surprise, recorded before any change: the bunch is not at equilibrium. The matched
    bunch starts at sigma_z 3.943 mm, sigma_delta 1.004e-3 (injection values); the 20 GeV equilibrium is
    sigma_delta 1.65e-4 (`sig_e_eq`). Wake off, sigma_delta falls to 5.4e-4 at turn 10000 and 3.1e-4 at
    turn 20000, so the last 20 % of 10000 turns sits in the damping transient. With wake, the 20000-turn
    run grows from turn about 16000 (sigma_delta 3.3e-4 to 8.0e-4) as the damped bunch crosses the
    threshold. The wake-off 3-seed spread of the tail is 0.003 %, so the pass rule is degenerate; against
    the 0.48 % floor the 10000-turn ratio (0.876) moves by +1.1 % (2.5e5 particles), -1.1 % (1000 slices),
    +3.1 % (250 slices). The wake-on runs sit 12 % below wake off at turn 10000, not explained.
    Conclusion: the design measures a transient; the success rule (wake off within 0.41 % of Twiss)
    cannot hold. Scan not submitted; redesign is a user decision. Plot
    CC `/sps/m4cast/FCCee/scratch/v23_analysis/s10/s2conv/` (conv.py, s2_conv_20261218.png).
- Spec change, study 2 (user, 2026-12-18, written before any run of it): the bunch starts at the 20 GeV
  equilibrium. SIGMAZ = linear-bucket sigma_z at sig_e_eq 1.649e-4 (`rf_scaling.rf_point`, injection V,
  E, U0): 0.6504 / 0.7215 / 0.7510 mm at 800 / 650 / 600 MHz. The question becomes the threshold of the
  equilibrium beam; the injection transient goes to study 4. Convergence pass rule: the differences
  are compared with max(3-seed std of the wake-off tails, 0.48 %), as the onset level.
  - Check (laptop, map, 800 MHz, wake off, 20000 particles, 3000 turns, seed 1): start at 0.6504 mm
    holds sigma_delta at 1.0075 sig_e_eq over the last 20 % (1.0063 at turn 0, sampling noise of
    20000 particles 0.5 %), sigma_z 0.654 mm flat; the injection start decays (5.15 sig_e_eq at turn
    3000). CC `.../v23_analysis/s10/s2eq/` (eq.py, s2_eqcheck_20261218.png).
  - Doubts that stop the scan until settled:
    1. Wake validity. The upstream wakes are potentials of a 0.4 mm bunch (CST header `sigma_z=0.4`);
       the scaled cavity term carries 0.49 / 0.53 mm at 650 / 600 MHz. The equilibrium bunch is 1.4 to
       1.6 times that length (`rf_scaling.py` assumed sigma_z >= 2.6 mm). Microwave structure shorter
       than the bunch is filtered, so a threshold from these wakes is biased high. Proposed test: the
       reference point with the wake further smoothed to 0.6 mm; a move above 0.48 % means shorter-bunch
       wakes are needed from upstream.
    2. N grid. It was set for the injection bunch. Keil-Schnell scaling (N_th proportional to
       sigma_delta^2 sigma_z at fixed ratio) from the onset seen at sigma_delta 3.3e-4, N 3e10, puts the
       equilibrium threshold near 4e9, at or below the grid's first point. Rough: frequency dependence of
       the impedance ignored. The convergence N (3e10) would sit far above threshold.
  - Exploratory placement scan (labelled exploratory, decides no result, places the grid and the
    convergence N): 800 MHz, equilibrium start, 2.5e5 particles, 500 slices, 10000 turns, seed 1, N
    5e8, 1e9, 2e9, 4e9, 8e9, 1.6e10, 3e10 with wake, plus wake off. CC, 4 x 8, 48G (29 GB peak at 2.5e5),
    3 h, submitted with xsh-submit at the clone's 9f53ff3 (no deploy while study 1 runs).
    Submitted 2026-12-18: CC 536359 to 536365 (N ascending), 536366 wake off (jp-090282).
  - Placement scan read (exploratory; CC `.../v23_analysis/s10/s2eqx/`: eqx.py, eqx.log,
    s2_eqx_20261218.png): 8 of 8 completed, no losses, 18 to 49 min, 24 to 30 GB. Wake off holds
    sigma_delta at 1.003 sig_e_eq. With wake, sigma_delta / wake off over the last 20 %: 0.984 (5e8),
    0.992 (1e9), 1.051 (2e9), 1.27 (4e9), 1.91 (8e9), 5.06 (1.6e10), 8.16 (3e10). From 2e9 the bunch
    blows up in the first 100 to 300 turns (matched to the bare bucket, not to the potential well) and
    is still damping at turn 10000: a transient again.
  - Surprise, recorded before any change: the longitudinal damping time at 20 GeV is 4.61 s (15245
    turns, `damp_s`), the 20 GeV plateau of both cycles 2.81 s (9281 turns), 0.61 damping times. The
    beam never approaches the 20 GeV equilibrium in operation; the equilibrium threshold (between 1e9
    and 2e9 on this one seed) is not an operating condition. The injection start with a window equal to
    the plateau is the operating case; the spec change above answers a question the machine does not
    ask. Back to the user before any further run.
- Spec change, study 2 (user, 2026-12-19, option 1; written before any run of it). Replaces the
  equilibrium start of 2026-12-18.
  - Question: does the injected bunch go unstable on the 20 GeV plateau, and from which N, at RF 600,
    650 and 800 MHz (Q' 2), and does Q' move it (800 MHz)?
  - Runs: injection start as the design of 2026-12-15 (matched bunch, sigma_z 3.943 / 4.374 /
    4.553 mm, sigma_delta 1e-3), 9281 turns (the plateau of both hold4s cycles), 1e6 particles,
    500 slices, seeds 1 to 3. N 0 (wake off), 1e9, 2e9, 5e9, 1e10, 2e10, 3e10, 4e10, 5e10, 7e10,
    1e11: 3 x 11 x 3 + Q' arm 33 = 132 jobs, 129 new (the 800 MHz wake-off runs are the conv runs
    529986 to 529988, read on their first 9281 turns, same seed and stream). `submit_microwave.sh scan`.
  - Metric: longitudinal emittance emit_s of each run over the wake-off run of the same group and
    seed, turn by turn, mean over the last 200 turns of the plateau (6 synchrotron periods; analysis
    convention, labelled). sigma_delta and sigma_z ratios reported with it. Reason, from the conv runs
    read on the plateau (1e6, 500 slices, N 3e10, seed 1): sigma_delta 0.866, sigma_z 1.277, emit_s
    1.189. The potential well lowers sigma_delta while the emittance grows, so a sigma_delta metric
    (step 8) would read growth as stability. Change of the step 8 metric for this study, stated here.
  - Onset level per group: 1 + max(3 seed std of the wake-off runs' emit_s, 0.72 %), the second term the
    step 7 bounds of sigma_delta and sigma_z added (0.48 + 0.24 %, emit_s ~ sigma_delta sigma_z; labelled).
    N_th per seed: first upward crossing, interpolated in log N; seed mean and std. The ratio curves
    over the plateau are reported at every N: they separate a growth that starts at injection
    (filamentation in the potential well) from one that develops on the plateau.
  - Success: in each group the onset is crossed between two grid points in every seed. Otherwise
    "below 1e9" or "above 1e11".
  - Convergence on the plateau window (conv runs, first 9281 turns, against the 1e6 / 500 reference;
    floor 0.72 % in emit_s, 0.48 % in sigma_delta): slices 1000 emit_s +0.09 %, sigma_delta +0.25 %:
    pass; slices 250 +5.2 %, +4.7 %: 500 needed. Particles 2.5e5 emit_s +1.5 %, sigma_delta +1.4 %: the
    1e6 value is not shown converged. A higher particle point is needed before the scan: 2e6 needs
    about 185 GB (29 GB at 2.5e5, 96 GiB at 1e6 on 4 ranks), above the CC cap of 150G. Open: CRIANN,
    or a memory investigation (89 kB per particle on 4 ranks against 12.5 kB on 1 rank on the laptop).
  - Not in scope: the ramp after the plateau (study 4).
  - Memory (2026-12-19): laptop, 4 ranks, cpu kernel, 1e5 particles: 7.1 / 7.0 / 7.2 GB at 100 / 1000 /
    3000 turns (no growth with turns); 9.8 kB per particle on 4 ranks, 3.1 kB on 1. CC, 4 x 8, 2.5e5
    particles, 300 turns: omp kernel (the `submit_tmci.sh` default) 24.8 GiB, 13 min 34; cpu kernel
    11.5 GiB, 15 min 19; total CPU time the same (1 h 01 / 0 h 60), so omp gives no speed here and
    doubles the memory. Outputs not bit-identical (thread reduction order): second moments differ by
    at most 2.2e-4 relative after 300 turns, below the 0.48 % floor by a factor 20. CC 575957, 575958
    (jp-3f2236).
  - Convergence point 4e6 (design of 2026-12-15, kept): 800 MHz, N 3e10, seed 1, 500 slices, 9281
    turns, KERNEL=cpu, 150G, wall 1 day. Compared on the plateau window with the 1e6 / 500 reference
    (omp kernel; kernel difference as above). Memory at 4e6 not measured; an OOM leaves the particle
    point open. Submitted 2026-12-19: CC 576498 (jp-e2bfd3).
  - 576498 tracked the 9281 turns in 7 h 40, then rank 0 was killed out of memory (150 GiB) in the
    shorter last chunk (81 turns): a second ParticlesMonitor while the chunk monitor was still held. The
    auto-resubmission (591037) was cancelled. Run folder kept.
  - Memory fixes (user request 2026-12-19: KERNEL=cpu, and fix the omp issue). Monitor: 240 B per
    particle and turn (xtrack 0.98.12), 24 kB per particle at 100-turn chunks, the main cost.
    1. 0d9a193: with KERNEL=omp the monitor was moved between two ContextCpu objects every chunk.
       Moved only off the host now.
    2. 95c4cb7: each rank held the full bunch twice; now its own particles only.
    3. 1afb025: the chunk monitor is released before the last-chunk monitor.
    Outputs bit-identical before and after each fix (laptop, 4 ranks, 4e5 particles, 300 turns, both
    context paths; 1e5 particles, 250 turns for fix 3). CC, 2.5e5 particles, 300 turns, after 1 and 2:
    omp 12.9 GiB (24.8 before), cpu 12.4 GiB (11.5 before); cpu 1e6 28.8 GiB (CC 579844, 579846,
    579848, worktree at 41632f7). Latest xtrack (0.122.0) and xobjects (0.8.0) release notes carry no
    related fix. omp against cpu speed: 9 min 21 against 16 min 15 (one run each, different nodes);
    not established.
  - 4e6 point resubmitted at 7f529ec (code as 1afb025), KERNEL=cpu, 150G (estimate about 95 GiB from 2.5e5
    and 1e6): CC 593694 (jp-207851).
  - 593694 out of memory again at the last chunk (150 GiB, 4 h 12; resume 607565 the same): xtrack keeps
    the last monitor in `tracker.record_last_track`, so 1afb025 freed nothing. c6e8f4c drops it too.
    Outputs bit-identical (laptop, 1e5 particles, 250 turns). CC, 1e6 particles, 250 turns (short last
    chunk): 38.3 GiB at 7f529ec, 29.6 GiB at c6e8f4c (28.8 GiB at 300 turns, no short chunk); CC 607857,
    607858. Chunk time at 4e6 with fixes 1 and 2: 2 min 40 per 100 turns (5 min before).
  - 4e6 point resubmitted at c6e8f4c, KERNEL=cpu, 150G: CC 615542 (jp-e9a3dd).
  - 615542 completed: 4 h 44, MaxRSS 100.5 GiB. Plateau window, last 200 turns, against 1e6 / 500:
    emit_s -0.42 %, sigma_delta -0.41 %, sigma_z -0.12 %, within the floors (0.72 %, 0.48 %). Along
    the plateau (emit_s, 200-turn means) 4e6 stays within +0.09 / -0.12 % of 1e6 up to turn 9000.
    Particles: 1e6 passes, one seed. Evidence `s10/s2conv4e6/` (s2_conv4e6_20261220.png).
  - Surprise (2026-12-20, not in the design): from turn about 9050 the 1e6 runs (500 and 1000 slices)
    show a step in emit_s / wake off of +1.5 to +2.5 % in 150 turns; 4e6 shows a smaller one. The
    last-200-turn window falls on it. Before the step, 1000 slices against 500 reads -0.52 % (turn
    6000), -1.00 % (8000), -1.29 % (9000), above the 0.72 % floor; the window value (+0.09 %) is the
    step cancelling the gap. The "slices 1000 pass" above holds only at the window and is withdrawn:
    500 slices is not shown converged in slices. Evidence s2_conv_endzoom_20261220.png. Rivals for the
    step: a noise-seeded burst whose onset depends on the macroparticle count, or a real onset near
    3e10 at the plateau end that the window will sample at every N near threshold. Not separated.
    Scan held; slice count and window: user decision. Run time 1000 slices not above 500 (CC 529983
    36 min, 529981 57 min, different nodes).
  - Checks (user go 2026-12-21; designed before running: seeds 2 and 3 at 1e6 / 500 to see whether the step
    moves with the seed, 2000 slices at seed 1 for slice convergence before the step): CC 664659 to 664661
    (jp-2e1cab), c6e8f4c, KERNEL=cpu, 9281 turns, 1 h 06 to 1 h 11, MaxRSS 29 GiB each. Ratio to the wake-off
    run of the same seed, 200-turn means:
    - Seeds at 1e6 / 500: spread at most 0.16 % up to turn 9000, 0.30 % peak to peak in the window
      (1.1886, 1.1903, 1.1866).
    - Slices against 500 (seed 1): 1000 -0.52 / -1.00 / -1.29 %, 2000 -0.67 / -1.25 / -1.61 % at turns 6000 /
      8000 / 9000. The gap per doubling falls by about 4 (1.29 then 0.32 % at 9000), second order: 2000 about
      0.1 % from the extrapolated limit, 1000 about 0.4 %, 500 about 1.7 % (above the 0.72 % floor).
    - The end step is in every run (seeds, particles, slices); its steepest slope falls at turns 9069 to 9249
      and moves with the seed (9246, 9246, 9097 for seeds 1, 2, 3). Reading (hypothesis, not tested): the
      bunch shortens through the plateau (SR damping, sigma_z 3.9 to 2.85 mm) until it crosses a bursting
      threshold near the plateau end at 3e10; the noise sets the onset turn. The window then reads a real
      onset with a seed jitter that the 3-seed spread carries. The step does not discriminate H1 from H2 as
      worded: both act.
    - Evidence `s10/s2conv4e6/` (checks.py, checks.log, s2_checks_20261221.png).
    - Proposal: 2000 slices for the scan (same run time and memory as 500), window unchanged. Particles
      1e6 (4e6 within 0.12 % before the step). Approved by the user 2026-12-21: scan at v23.9.3 (fixed-energy
      runs bit-identical to c6e8f4c), `submit_microwave.sh` WAKE_SLICES 2000, 48G, 8 h.
  - Scan submitted 2026-12-21 at ead2f37: CC 675638 to 675772 (jp-421f2e). 115 completed; 14 failed at
    12 to 16 min with ENOSPC on `/pbs/throng` (m4cast group quota 100G; run state there, results on
    `/sps`). Likely cause, not proven: each run keeps checkpoint, previous checkpoint and the one being
    written (81 MB each at 1e6), about 31 GB for 129 synchronised runs on top of about 59 GB in use. The
    14 rerun unchanged at ead2f37: CC 690856 to 690869 (jp-3b73c0), all completed, 1 h 12 to 1 h 27,
    29 GiB. 129 of 129 hold 9281 turns, no particle lost.
  - Result under the approved rule (emit_s ratio, last 200 turns; wake-off seed spread 0.009 to 0.021 %,
    so the onset level is the 0.72 % floor, 1.0072, in every group). Crossed between 2e9 and 5e9 in every
    seed of every group: success as defined. N_th seed mean and std: 600 MHz Q' 2 4.35e9 +- 0.04e9;
    650 MHz Q' 2 4.28e9 +- 0.24e9; 800 MHz Q' 2 4.28e9 +- 0.12e9; 800 MHz Q' 0 4.35e9 +- 0.17e9.
    Q' effect at 800 MHz +0.07e9 against 2 combined std 0.41e9: not resolved. Frequency differences
    below 0.1e9, below their 2 combined std: none resolved.
  - Surprise, recorded before any change. Two regimes on the plateau curves:
    1. From about 5e9 to 5e10: emit_s grows slowly over the plateau (+0.8 % at 5e9, +3 % at 1e10,
       +15 to 19 % at 3e10, +33 to 41 % at 5e10) with sigma_delta below wake off (0.82 to 0.88) and
       sigma_z above: potential-well lengthening with slow emittance growth, no microwave signature.
    2. At 7e10 and 1e11 in every group and seed (and 650 MHz seed 3 at 5e10): emit_s jumps by 1.3 to 2
       within a few hundred turns at a seed-dependent turn, sigma_delta 1.21 to 1.52 of wake off: the
       microwave signature. sigma_delta crosses 1 between 5e10 and 7e10 (one grid interval).
    The approved rule fires in regime 1, and on a smooth curve its location is set by the labelled 0.72 %
    floor. The values above are therefore "emit_s growth above 0.72 % within the plateau", not a
    microwave threshold. A rule for regime 2 is a new analysis: user decision.
  - Evidence CC `/sps/m4cast/FCCee/scratch/v23_analysis/s10/s2scan/` (scan.py, scan.log,
    s2_scan_20261221.png, rerun sel.txt and submit.log).
- Study 2, regime 2 (user, 2026-12-21; new analysis, written before any run of it). The emit_s rule above is
  kept and reported as "emit_s growth above 0.72 % within the plateau".
  - Question: from which N does the injected bunch burst on the plateau (microwave), per group?
  - Metric: sigma_delta of each run over the wake-off run of the same group and seed, mean over the last
    200 plateau turns. Onset level per group 1 + max(3 seed std of the wake-off runs' sigma_delta window
    values, 0.48 %). The floor does not place the crossing: below the burst the ratio is 0.82 to 0.88,
    above it 1.21 to 1.52.
  - N_th,burst per seed: first upward crossing on the full grid (scan plus the points below), interpolated
    in log N; seed mean and std. Q' effect at 800 MHz and frequency differences with 2 combined std, as
    the design of 2026-12-19.
  - Runs: the four groups, N 4.5e10, 5.5e10, 6e10, 6.5e10, seeds 1 to 3, scan settings otherwise
    (1e6 particles, 2000 slices, 9281 turns, KERNEL=cpu, 48G, 8 h): 48 jobs, `submit_microwave.sh fine`.
    The wake-off references are the scan's.
  - Success: in each group the level is crossed between two grid points in every seed. Otherwise
    "below 4e10" or "above 1e11".
  - Not in scope: the burst onset turn, the burst dynamics (spectrum, bunch profile).
  - Result (2026-12-22). CC 707469 to 707516 (jp-a37f34), 48 of 48 completed, 9281 turns, no particle lost.
    Wake-off sigma_delta seed spread 0.004 to 0.011 %, so the level is the 0.48 % floor, 1.0048, in every
    group. Crossed between two grid points in every seed of every group: success as defined.
    N_th,burst seed mean and std: 600 MHz Q' 2 5.16e10 +- 0.02e10; 650 MHz Q' 2 5.00e10 +- 0.24e10;
    800 MHz Q' 0 5.32e10 +- 0.29e10; 800 MHz Q' 2 5.48e10 +- 0.28e10. Q' effect at 800 MHz +0.16e10
    against 2 combined std 0.80e10; frequency differences -0.32e10 (600 - 800), -0.48e10 (650 - 800),
    +0.16e10 (600 - 650), each below its 2 combined std: none resolved. Below the burst the ratio falls
    to 0.82 to 0.87; above it 1.17 to 1.62.
  - Caveat, read from the curves: the burst comes at a seed- and N-dependent turn, from the first few
    hundred turns (1e11 at 800 MHz) to about 9100 (800 MHz Q' 2 seed 1 at 5.5e10), while the bunch is
    still shortening toward
    equilibrium. The values are "burst within 9281 turns of injection", not a threshold of the
    equilibrium bunch; a lower N may burst later.
  - Evidence CC `/sps/m4cast/FCCee/scratch/v23_analysis/s10/s2fine/` (regime2.py, regime2.log,
    s2_regime2_20261222.png).

Diagnostic K, K. H. Kim's bare-Cu TMCI scan (2026-12-21, user go for diagnostic runs; written before any run).
- Observation (exploratory, his outputs read only: CC kkim/FCC_France_HEB_Tracking, jobs 64766153 to 64766165,
  results /sps/m4cast/FCCee/_results/fcc_ee_booster_pywit_model/xsuite_heb_v22/): our v21 driver patched by
  `stage_fcc_france.py`, V26.2 map at ds_cell_exp.235, bare-Cu tracking wake (budget 4161ccc), 20 GeV,
  1e6 particles, 40000 turns, Q' +2 (V26.2 natural chromaticity, computed: dqx = dqy = 2.000), damper, IBS,
  unmatched bunch, 1 rank, omp. Same xwakes 0.2.6 and xtrack 0.98.12 as ours.
  - 1e10, 2e10: stable. From 1e11 to 5e11: both planes jump within 20 to 300 turns (centroid above 10 um at
    turn 21 to 84 in x, 26 to 110 in y; emit_x x107 to x830, emit_y x35 to x460; sigma_delta 1e-3 to 3.5e-3),
    then damp at the SR rate (emit_y time about 15500 turns, amplitude 30490). 5e10: vertical only (emit_y
    x560, emit_x x1.9), single event near turn 4000.
  - His conversion checks out: units (ns, V/pC, V/(pC mm) to SI), loss-positive sign, tracking table = ring
    table x 1.4927 (x), 0.4606 (y). The tables end at 20 mm with W_x 6.8 V/(pC mm); his slicing spans the bunch
    extent widened by 50 %, so the wake is cut inside the bunch.
  - Evidence: keon_tmci_evidence_20261221.png (to CC v23_analysis/keon/).
- Question: what makes the bunch blow up at injection from 1e11 (and at 5e10 in y), and does it carry over to
  our code?
- Hypotheses:
  - H1 applied transverse wake too strong in his chain (reader, WakeFromTable configuration, driver).
  - H2 injection transient of the unmatched bunch (4 mm, sigma_delta 1e-3, loss of about 4 MeV per turn at
    1e11 from the wake): longitudinal mismatch to the potential well, sigma_delta jump, transverse coupling
    of that transient.
  - H3 v21 map deficiencies fixed since (KNOWN_ISSUES 21 damper 619 turns, 22, 28, 35, 36, 37).
  - H4 the wake cut at 20 mm.
  - H5 the new bare-Cu budget is stronger than the V26.1 tables where it matters.
  y before x at 5e10: beta x kick factor (4 mm) at the kick point is 512 V/pC in y against 435 in x
  (149.8 x 3.42, 39.2 x 11.10); reading, not tested.
- Runs and checks:
  - R1 (laptop, no tracking): one pass of a rigid Gaussian bunch (4 mm, offset 1 um in x and y) through his
    `read_wake` and `WakeFromTable` configuration and through our `read_wake_table` path. Measured mean kick
    against q N k_perp offset / p0c from the table's 4 mm kick factor. Pass: within 2 %. Fail supports H1.
  - R2 (running, no new job): our study 3 pilot (v23, V26.1, 1e11 and 2.5e11, Q' 0, matched, no damper or
    IBS). An injection jump of the same kind supports H2 or H5 against H3.
  - R3 (CC, map, v23, V26.1, our 800 MHz table): his settings otherwise (Q' 2, damper, IBS, unmatched,
    1e6 particles, 5000 turns), N 5e10, 1e11, 2e11, seed 1; and the same with BUNCH=matched. Reproduces his
    jump: H2 (matched removes it) or H5; does not: H3.
  - R4: R3 unmatched with our table cut at 20 mm (zero beyond), 5e10 and 1e11. Against R3: H4.
  - R5: R4 with the new bare-Cu ring table (cut by construction), 5e10 and 1e11. Against R4: H5. Needs the
    unit-aware reader (fix 6: units and <beta> from the ECSV header).
  - Reader check, correction recorded 2026-12-21 before R5 runs: the 1e-3 test against the published 4 mm
    factors was set after 1 % gaps had been seen and cannot hold (wake integral cut at 20 mm against an
    impedance integral). Replaced by: T1 legacy tables read bit-identically (8 of 8), T2 budget table equal to
    the hand conversion (ns, V/pC, V/(pC mm) to SI; exact), T3 one-pass kick of a 4 mm bunch within 0.2 % of
    the table's kick factor (x and y 0.9989), T5 cut table equal to the reference to 20 mm and zero beyond.
    All pass. Reported: from the wake, bare Cu 4 mm loss 266.73 V/pC, x 7.433, y 7.429 V/(pC mm) against the
    published 251.94, 7.4985, 7.4127 (+5.9, -0.9, +0.2 %); open, a question on the budget export.
  V26.1 in R3 to R5: v23 does not run V26.2 yet (alpha_c 8.948e-6 against 9.2375e-6 fails the table check);
  the lattice difference is a stated confounder, his runs stay the V26.2 reference.
- Plots: per run emit_x, emit_y, centroids, sigma_delta, sigma_z over the first 1000 turns and the run;
  R1 kick bars; one figure per hypothesis pair.
- Correction by outcome: H1 fix the chain; H2 matched injection in his runs and ours; H3 his runs move to v23;
  H4 wakes to 200 mm (budget export from the impedance, or from the component tables) and slicing within the
  wake length; H5 a budget result, reported.
- Cost: R3 to R5 10 map jobs (6, 2, 2) of about 1 h at 1e6 particles, 5000 turns (CC, 4 x 8, 48G).
- Result (2026-12-22). R3 CC 709713 to 709719 (jp-b5082e, worktree at 02e6ced), R4 and R5 710140 to 710143
  (b1465d4), all completed, 5000 turns, seed 1. R2 read from the study 3 wake test 675822 to 675824.
  Per run: max emit / turn 0 (x, y), first turn with |centroid| above 10 um (x, y).
  - R3 our 800 MHz table, unmatched: 5e10 x210 / x1.00, 134 / none; 1e11 x210 / x1.00, 45 / none;
    2e11 x520 / x1.01, 24 / none. Matched: 5e10 x206, 134; 1e11 x195, 43; 2e11 x482, 24; y none.
  - R4 cut at 20 mm: 5e10 x209, 134; 1e11 x201, 46; y none. Same as R3.
  - R5 bare-Cu budget: 5e10 x1.00 / x1.08, none / 4835; 1e11 x99 / x59, 86 / 122.
    Keon (v21, V26.2, same table): 5e10 x1.00 / x555, none / 3839; 1e11 x107 / x50, 84 / 110.
  - R2 (v23, Q' 0, no damper, no IBS, matched): 1e11 (0.6 mm table) x257, 43; 2.5e11 x717 (0.4 mm) and
    x706 (0.6 mm), 22 and 21; y none.
  - Reading: H1 ruled out (R1), and v23 reproduces his 1e11 run with his table (H3 does not explain it;
    V26.1 against V26.2 changes it little at 1e11). H2 ruled out: matched jumps as unmatched. H4 ruled out:
    the cut changes nothing. H5: the table sets the plane: our 800 MHz table drives x only, the budget drives
    both, y first at low N, as beta x k_perp predicts (budget 512 y against 435 x). Q', damper and IBS do not
    remove the jump (R2). The 5e10 vertical event comes late (3839, 4835 turns) and is not compared further.
  - New observation, consistent with a fast transverse instability (mode coupling not shown, no tune
    spectrum read): with our 800 MHz table the x centroid grows from 5e10 within 134 turns, at Q' 0 and 2,
    with or without damper. The study 3 grid starts at 5e10: its first wake-on point is already unstable in
    x, so the TMCI threshold at 800 MHz lies below the grid. Study 3 grid to revise before its scan.
  - Correction by outcome: none on Keon's chain or ours. A budget result, to report: the budget wake
    moves the instability to both planes, y first. Wakes beyond 20 mm not needed for this effect.
  - Evidence CC `/sps/m4cast/FCCee/scratch/v23_analysis/diagk/` (diagk.py, diagk.log, diagk_20261222.png).

Study 3 design, TMCI (2026-12-18, written before any run; proposed, to approve). Replaces the v22 TMCI scan
(`submit_rf_campaign.sh tmci`, R-0003 to R-0007, R-0009, withdrawn by R-0010).
- Question: at 20 GeV, for RF 600, 650 and 800 MHz, at which N does mode 0 meet mode -1 and the transverse
  centroid start to grow, in x and y?
- Physics: as v22 TMCI: all wake columns, SR with quantum excitation; IBS, damper, space charge, jitter off.
  Q' 0 (CHROMA=0, Q'' kept; map validated at Q' 0 and 2 from v23.9.1). 20 GeV fixed (MODE=z), matched bunch
  at the study 2 sigma_z. Moments and tunes on (MOMENTS=1, COMPUTE_TUNES=1), as v22.
- Runs: origin map, v23 tag at submission, particles and wake slices from the study 2 convergence (1e6 and
  500 unless it fails), seeds 1 to 3. N: 0 (wake off, reference of the group), 5e10, 1e11, 1.4e11, 1.8e11,
  2.5e11, 3e11, 3.5e11. 3 x 8 x 3 = 72 jobs.
- Decided (user, 2026-12-21):
  - Purpose: TMCI and its modes at fixed energy, integrated over many turns; the operating threshold is read
    on the ramp (study 4). Turns: 1.5 to 2 transverse damping times (user: the usual span for
    non-destructive instabilities). At 20 GeV the transverse amplitude damping time is 9.22 s, 30490 turns
    (table, `DAMPING_TIME_X_INJECTION`); the longitudinal one is half (15245 turns; emit_s fit on the wake-off
    run 529986: emittance time 7620 turns). 61000 turns (2.0), confirmed by the user 2026-12-21 (replaces the
    15000 / 60000 choice).
  - 4e11 and 4.5e11 added at the three frequencies: 90 jobs.
- Consequences to settle before the scan:
  - Over 61000 turns the bunch damps from the injected 3.9 to 4.6 mm toward the 20 GeV equilibrium (0.65 to
    0.75 mm at low N; longer at TMCI intensities from potential well and microwave). The wake doubt of
    study 2 (0.4 mm wake potentials) then applies here: the 0.6 mm smoothing test runs at one point first
    (user go 2026-12-21; test design below, written before running).
  - Particles and slices from the study 2 convergence: 1e6, 2000 slices (proposed 2026-12-21, user
    decision pending); the slice convergence was read on the longitudinal plane only.
  - Cost: study 2 runs take 1 h 10 per 9281 turns at 1e6 (CC, 4 x 8, cpu kernel), so about 8 h per job plus
    moments and tunes; 90 jobs about 24 000 core-hours. Memory with tunes on (chunk 100) to measure in the
    pilot.
- Metrics and levels: step 8 (approved 2026-11-25). Growth fit over the growth phase, verdict at 3 standard
  errors above 0 in every seed; followed mode-0 shift (Welch) and merge with mode -1; emit_x and emit_y over
  the wake-off run of the group and seed, onset at 1 + max(3 seed std, 1.33 %) (emit_x step 7 bound).
  Threshold per seed interpolated in log N; seed mean and std.
- Checks run with the scan: 9.5 wake window, the highest N with the window doubled at the same slice width,
  800 MHz, 3 seeds, pass if growth rate and mode-0 shift agree with the default within
  2 sqrt(var_1 / 3 + var_2 / 3) (needs `WAKE_MARGIN` in `submit_tmci.sh`); short-run test as written above
  (one group, 3 N, 3 seeds, kicked 0.1 sigma, 2000 turns). 9.7 not needed (one map, no 16-cut map).
- Success: per group and plane, a threshold bracketed by two grid points in every seed, or "above the top
  N" stated.
- Cost and site: wall time from the study 2 convergence runs (same particles and wake), plus moments; 96G as
  v22. CC unless CRIANN is back.

Study 3 wake test (2026-12-21, written before any run; user go 2026-12-21). Also the study 3 pilot.
- Question: over 61000 turns the bunch damps toward 0.65 mm (800 MHz, low N). Do the study 3 results depend
  on wake structure shorter than the 0.4 mm table smoothing reaches?
- Instrument: `rf_scaling.py --f_rf 800e6 --smooth_mm 0.6` writes `heb_wake_rf800_ref_s0.6.csv`, the same model
  convolved with a Gaussian of sqrt(0.6^2 - 0.4^2) mm. Loss and kick factors of Gaussian bunches from 4 to 0.45 mm
  agree with the 0.4 mm table to 5e-5 (convolution check), so the two tables differ only in structure below
  about 0.6 mm, which only tracking reads.
- Runs: study 3 settings (800 MHz, map, CHROMA=0, all wake columns, SR with quantum excitation, IBS, damper,
  space charge and jitter off, matched injected bunch 3.943 mm, 1e6 particles, 2000 slices, MOMENTS=1,
  COMPUTE_TUNES=1, KERNEL=cpu, 61000 turns, seed 1), N 1e11 and 2.5e11, each with both tables: 4 jobs.
  64G, 1 day 12 h (no measured run with tunes at 1e6; study 2 gives about 7.6 h for 61000 turns without
  tunes).
- Metric: 0.6 mm run over 0.4 mm run, same N and seed: emit_x, emit_y, sigma_delta, sigma_z, mean of the last
  2000 turns; step 8 growth verdict in x and y; sigma_z along the run (which bunch length is reached).
- Pass: every ratio within the step 7 bounds (emit_x and emit_y 1.33 %, sigma_delta 0.48 %, sigma_z
  0.24 %) and the same growth verdict at both N. Pass: the 0.4 mm tables serve study 3. Fail: wakes of shorter
  bunches are needed from upstream (K.H. Kim); study 3 waits. One seed: the 1e6 seed spread (0.16 %
  longitudinal, study 2) is below the bounds.
- Pilot readings from the same jobs: wall time and MaxRSS with tunes on, to size the 90 jobs.
- Result (2026-12-23). CC 675822 to 675824 completed (61000 turns); 675821 (1e11, 0.4 mm) failed at start on
  the full `/pbs/throng`, so only 2.5e11 has a pair. 0.6 over 0.4 mm, last 2000 turns: emit_x +1.55 %,
  emit_y +3.21 %, sigma_delta -28.9 %, sigma_z -14.2 %: all four outside the bounds. FAIL as written.
  Both tables give an x jump in the first turns (x>10 um at turn 22 and 21, emit_x x717 and x706).
  The curves differ in kind: 0.4 mm keeps a high sigma_delta (1.7e-3, 7.5 mm) without relaxation cycles;
  0.6 mm shows sawtooth bursts around 1.2e-3 and 6.4 mm.
  - Surprise, recorded before any change: the design took one seed because the 1e6 seed spread is 0.16 %
    (study 2, below the burst). Above the burst the seed spread is tens of % (regime 2: sigma_delta ratio
    1.17 to 1.62 across seeds at the same N), so one seed cannot separate the table from the seed here.
    The fail stands as written; whether it is the table is not shown.
  - Pilot: 6 h 10 to 7 h 37 for 61000 turns with tunes, MaxRSS 32 to 33 GiB (64G requested).
  - Evidence: s3_wake_test_20261223.png, wake_test.py (CC `v23_analysis/s3wake/`).
- Wake test with seeds (user, 2026-12-23: rerun with seeds; if needed, re-extract the wakes for a shorter
  bunch). New analysis, written before any run of it.
  - Question unchanged. Runs: the settings above, both tables, N 1e11 and 2.5e11, seeds 1 to 3, all at one
    commit (ff8081f or later): 12 jobs. Seed 1 repeats 675822 to 675824: bit-identical expected (same seed,
    code changes since 27ac178 only in paths these runs do not use, T1 for the reader); reported.
  - Metric per quantity (emit_x, emit_y, sigma_delta, sigma_z, last 2000 turns) and N: table effect
    d = mean_0.6 / mean_0.4 - 1 over seeds; seed noise e = 2 sqrt(var_0.6 / 3 + var_0.4 / 3) / mean_0.4.
    Growth verdict (x and y centroid above 10 um, first turn) per run.
  - Pass: in every quantity at both N, |d| within the step 7 bound, or |d| <= e (no table effect resolved).
    e is reported; above 10 % the test is underpowered for that quantity, stated as such (user decision).
  - Fail (|d| above both in any quantity): structure below 0.6 mm matters. Wakes re-extracted for a shorter
    bunch (0.2 mm, under a third of the 0.65 mm equilibrium) from the impedance model, since `rf_scaling.py`
    can only lengthen; source to identify (budget repository or K. H. Kim); then 0.2 against 0.4 mm, same test.
  - Cost: 12 jobs, 4 x 8, 64G (33 GiB measured), 12 h (7.6 h measured), CC, after the run-state move.
  - Runs (2026-12-23): CC 790392 to 790403 (jp-e96ee2, ff8081f). All reached the 12 h limit at turns 54700
    to 56900 (71 s per 100 turns, not the 7.6 h measured before) and resumed by themselves (811066 to
    811119, generation 1), all completed. Reading: `v23_analysis/s3wake` (wake_seeds.py, wake_seeds.log,
    s3_wake_seeds_20261223.png, resume.txt). Next runs of this size: 16 h.
  - Result, d (e): 2.5e11: emit_x -5.7 % (10.6 %), emit_y +1.7 % (3.6 %), sigma_delta -29.5 % (3.4 %),
    sigma_z -14.0 % (1.8 %). 1e11: emit_x -15.3 % (21.2 %), emit_y -0.1 % (14.1 %), sigma_delta +10.7 %
    (25.6 %), sigma_z +3.4 % (9.6 %). FAIL: at 2.5e11 the table effect on sigma_delta and sigma_z is resolved,
    8 to 9 times the seed noise and far above the bounds. At 1e11 three of four quantities are underpowered
    (e above 10 %); the curves differ in kind there too (0.6 mm: sawtooth bursts, 0.4 mm: small oscillation).
  - Growth: every run has x above 10 um by turn 19 to 53, both tables; y only 1e11 seed 3 (turn 99, both
    tables). emit_x grows from 0.51 nm to about 100 nm (1e11) and 250 nm (2.5e11). Consistent with the
    diagnostic K finding: this table is unstable in x from 5e10.
  - Bunch length: sigma_z never goes below the injected 3.94 mm in these runs (minimum 3.94 mm at turn 32 at
    1e11; 2.5e11 ends at 7.6 mm). The question's premise (damping toward 0.65 mm) does not hold above the
    threshold; the table matters through the structure the instability builds inside a 4 to 8 mm bunch.
  - Seed 1 against 675822 to 675824: not bit-identical. The turn-0 bunch differs in the last float32 digit
    (about 1e-7 relative), inputs and environment identical, so the difference is floating-point rounding in
    the bunch generation; old runs on ccwslurm0373 and 2081, new on 0086, 0095, 0104 (other node type,
    64 against 512 cores). Not the resume (differs from turn 0). Same-node reproduction not tested. The
    expectation "bit-identical" was wrong for runs on different node types.
  - Next, as designed: wakes for a 0.2 mm bunch from the impedance model, then 0.2 against 0.4 mm. The budget
    repository gives impedances to 50 GHz only; a 0.2 mm Gaussian still has 98 % of its amplitude at 50 GHz,
    so the 0.2 mm wake needs the model itself (pywit model of K. H. Kim) or impedances to higher frequency.
    Slicing resolves it (2000 slices over 39 to 77 mm: 0.02 to 0.04 mm).
  - Source of a 0.2 mm wake (2026-12-23, exploratory; `v23_analysis/s3wake/rw02`). Upstream model
    KeonHKim/fcc_ee_booster_pywit_model at b6ba381c. RF cavities, BPM and bellows: CST wake potentials of a
    0.4 mm bunch (`cpw=15; sigma_z=0.4` headers) and impedances of 3 mm runs; a 0.2 mm wake of these needs new
    CST runs (0.4 to 0.2 mm cannot be deconvolved). Resistive wall (NEG 150 nm on Cu, 30 mm): IW2D impedance
    to 100 THz (`*_high.dat`) and point-charge wakes. Convolving the point-charge wakes with a 0.4 mm Gaussian
    rebuilds the upstream 0.4 mm RW wakes (= our component files) to 4e-14 of the peak (long) and 1e-14
    (dipole x): the route to 0.2 mm is the one upstream used. Peaks at 0.2 mm: long 9.5e4 V/pC against 2.5e4,
    dipole x 6.9e4 against 3.9e4 V/pC/m.
  - Which component carries the 0.4 to 0.6 mm difference (L2 of W(0.4) - W(0.6) over s in -1 to 30 mm): RW
    102 % long, 104 % x, 102 % y of the total difference; RF, BPM, bellows 0 to 5 % each. In the RW long wake
    52 % of the L2 sits below 0.6 mm. The table effect is the resistive wall. The geometric share at 0.2 mm is
    not known without CST; from 0.4 to 0.6 mm it is at most 5 %.
  - Not checked: the conductivity model of the IW2D run at hundreds of GHz (DC or AC conductivity, NEG
    properties) [UNVERIFIED]. The updated budget (`neg_cu_rough`, 0.30 um roughness) adds high-frequency
    impedance: the same check applies when the campaign moves to it.

Wake smoothing ladder, study 3 (2026-12-23, written before any run; proposed, to approve).
- Question: does the study 3 result converge as the RW wake is resolved below 0.4 mm?
- Tables: T0.4 = `heb_wake_rf800_ref.csv` (runs 790392 to 790400 reused); T0.2 = the same with the RW term
  rebuilt at 0.2 mm from the upstream point-charge wakes, RF, BPM and bellows kept at 0.4 mm (labelled hybrid:
  geometric structure below 0.4 mm absent). One factor changes: the RW smoothing.
- Code: `rf_scaling.py` option for the RW term from the point-charge wakes at a given sigma (the three
  point-charge files added to `_inputs/wake_components` with their sha256 and source commit); `wake_table.py`
  entry for T0.2 (same <beta>, same components). Check before any run: the option at 0.4 mm writes a table
  equal to `heb_wake_rf800_ref.csv` to rounding.
- Runs: T0.2, N 1e11 and 2.5e11, seeds 1 to 3, study 3 settings as the wake test: 6 jobs, 4 x 8, 64G, 16 h.
- Metric and pass: as the wake test, T0.2 against T0.4 (d, e, step 7 bounds, growth). Pass: converged at
  0.4 mm, study 3 uses T0.4. Fail: not converged; 0.1 mm next (same route), and the CST question for the
  geometric terms goes to K. H. Kim. Underpowered cells (e > 10 %) reported as such.
- Approved by Adnan Ghribi 2026-12-23 (impedance work in the impedance repository, new branch with README).
- 0.2 mm RW wakes: fcc-impedance branch `heb-rw-short-bunch-wakes`, commit 4689853
  (`heb_fccee/Example/rw_short_bunch_wakes.py`, outputs and README in `.../neg150nm/short_bunch/`). The
  script rebuilds the published 0.4 mm RW files first: 4e-11 (long) and 7e-10 (dipole) of the peak for
  s <= 198 mm; the point-charge wakes end at 200 mm, so the last 5 sigma lack the source beyond (files valid
  for s <= 199 mm, far outside the slicing window).
- Code: `rf_scaling.py --rw_sigma_mm 0.2` (RW from `W_rw_*_s0.2.txt`, other terms at 0.4 mm; refused with
  `--smooth_mm`); inputs in `upstream.yaml` (source `wake_rw_short`) and `provenance.json`; T0.2 =
  `wake_scaled/heb_wake_rf800_ref_rw0.2.csv` (sha256 35686fd6), <beta> entry in `wake_table.py`.
- Checks before any run: the default rebuilds `heb_wake_rf800_ref.csv` bit-identical; T0.2 - T0.4 equals the
  RW change to 6e-16 of the peak; loss and kick factors of Gaussian bunches (each term deconvolved by its own
  length) agree to 1.3e-7 at 4 mm and 1.0e-6 at 0.5 mm: the tables differ only below 0.4 mm.
- Runs: CC 821993 to 821998 (jp-60af77, at 063ceb5), all completed in 6 h 42 to 9 h 08, no resume.
  Reading: `v23_analysis/s3wake/ladder` (ladder.py, ladder.log, s3_ladder_20261224.png); local copies
  checked against the CC sha256.
- Result, d = T0.2 / T0.4 - 1 (e = seed noise): 1e11 sigma_delta +110.5 % (2.6), sigma_z +45.7 % (0.9),
  emit_x -34.8 % (34.6, underpowered), emit_y +2.3 % (12.9, underpowered); 2.5e11 sigma_delta +43.0 % (9.9),
  sigma_z +28.7 % (7.7), emit_x -14.8 % (9.7), emit_y +0.6 % (2.0). FAIL: not converged at 0.4 mm. At 1e11
  sigma_delta settles at 1.52e-3 (T0.4: 0.75e-3) and sigma_z at 6.3 mm (4.3 mm); the gap opens in the first
  few hundred turns, before the 12 h resume of the T0.4 runs. x growth onset unchanged (41 to 53 turns at
  1e11, 19 to 26 at 2.5e11). Same direction as T0.6 (sigma_delta -29.5 % at 2.5e11): the sharper the RW
  wake, the larger the blow-up.
- Rival explanations: (a) physical, the RW wake below 0.4 mm drives the longitudinal blow-up; (b) numerical,
  slicing too coarse for the sharper wake; (c) the IW2D conductivity model at hundreds of GHz (not checked,
  tracking cannot test it). Slicing: fixed cuts from the turn-0 bunch with a 50 % margin each side
  (`utilities62.py` `_set_wake`), estimated window 77 mm, 0.039 mm per slice at 2000 slices: about 10
  slices per sigma at 0.4 mm, 5 at 0.2 mm, 2.6 at 0.1 mm (estimate from the code, not read from the output).
  The 0.1 mm step at 2000 slices would not separate (a) from (b): held until the slice check.
- Not checked: at 2.5e11 sigma_z reaches 15 mm against an estimated half window of 38 mm (2.6 sigma);
  particles outside the cuts get no wake kick. Affects both tables and the study 3 runs; needs a count of
  particles outside the window.

Slice check at 0.2 mm, study 3 (2026-12-24, written before any run; approved by Adnan Ghribi 2026-12-24).
- Question: is the T0.2 result resolved by 2000 slices?
- Runs: T0.2, N 1e11, seeds 1 to 3, WAKE_SLICES=4000, all else as the ladder (map, matched, Q' 0, 1e6
  particles, 61000 turns): 3 jobs, 4 x 8, 64G, 16 h, worktree `xsuite_heb.v23-ladder` at 063ceb5.
- Metric: as the ladder, 4000 slices against 821993 to 821995 (d, e, step 7 bounds) for sigma_delta and
  sigma_z; emit_x and emit_y reported.
- Pass: the slicing resolves 0.2 mm; the blow-up stands as physical for this wake model, 0.1 mm next with
  8000 slices, and the CST question goes to K. H. Kim. Fail: slicing not converged at 0.2 mm; study 3 first
  needs a slice convergence study.
- Runs: CC 849874 to 849876 (jp-1292b2, at 063ceb5), all completed in 12 h 41 to 13 h 20 (2000 slices:
  6 h 52 to 9 h 08). Reading: `v23_analysis/s3wake/slices` (slices.py, slices.log, s3_slices_20261224.png);
  local copies checked against the CC sha256.
- Result, d = 4000 / 2000 slices - 1 (e = seed noise): sigma_delta +0.15 % (0.24), sigma_z +0.13 % (0.21),
  both within the step 7 bounds (0.48 %, 0.24 %); emit_x +19 % (66, underpowered), emit_y -0.8 % (11,
  underpowered). x growth onset identical per seed (42, 41, 53). PASS: 2000 slices resolve the T0.2 run;
  explanation (b) ruled out at 0.2 mm. The blow-up stands as physical for this wake model; (c) stays open.
- Approved by Adnan Ghribi 2026-12-25: 0.1 mm step (RW at 0.1 mm, 8000 slices, 6 jobs); the RW limits of 0.4 against 0.2 mm discussed before the message to K. H. Kim.
- 0.1 mm step, implementation: RW wakes at 0.1 mm on fcc-impedance `heb-rw-short-bunch-wakes` 83089a2 (same
  script and 0.4 mm rebuild check; files valid for s <= 199.5 mm). Peaks: long 5.30e5 V/pC (0.2 mm: 9.52e4),
  dipole 1.47e5 V/pC/m (6.94e4). The 0.1 mm wakes carry a damped oscillation of period about 0.35 mm (about
  0.9 THz) over the first 1.5 mm, absent at 0.4 mm: the step tests the RW model where its conductivity model
  is least checked. T0.1 = `wake_scaled/heb_wake_rf800_ref_rw0.1.csv` (sha256 c945738e), <beta> entry in
  `wake_table.py`. Checks before runs: default and T0.2 rebuilt bit-identical; T0.1 - T0.4 equals the RW
  change to 2e-16 of the peak; loss and kick factors of 4 to 0.5 mm bunches agree to 1.3e-6.
- 0.1 mm step, runs: T0.1, N 1e11 and 2.5e11, seeds 1 to 3, WAKE_SLICES=8000 (about 10 slices per sigma, 36
  per oscillation period, estimate), all else as the ladder: 6 jobs, 4 x 8, 64G, 36 h (4000 slices took
  13 h). Metric and pass as the ladder, T0.1 against T0.2 (821993 to 821998). Pass: converged at 0.2 mm.
  Fail: not converged; the result depends on the RW model above about 0.5 THz.
- Consequence: at 1e11 and 2.5e11 the study 3 equilibrium depends on the RW wake below 0.4 mm, which T0.4
  smooths away; other wake-on runs on T0.4 to be listed and checked. Next per the design: 0.1 mm with 8000 slices, and the CST question to K. H. Kim.
- RW impedance against the smoothing (exploratory, 2026-12-25; `v23_analysis/s3wake/zspec`): a two-layer
  surface-impedance model (NEG 150 nm on thick Cu, DC conductivities, round pipe) matches the IW2D
  longitudinal impedance to 0.4 % from 1 GHz to 3 THz. From 100 to 400 GHz the NEG raises Im Z 2.5 to 4.7
  times and Re Z 1.05 to 1.6 times over bare Cu; resonance at 0.9 THz (bare Cu 1.9 THz). Ring |Z/n| stays near
  3 mOhm up to the resonance (bare Cu falls as f^-1/2). Boussard threshold at 1e11: 1.5 mOhm (T0.4
  equilibrium), 8.8 mOhm (T0.2). The smoothed |Z/n| stays above 1.5 mOhm up to 148, 285 and 894 GHz for 0.4,
  0.2 and 0.1 mm. Without wake the bunch would damp to sigma_delta 1.6e-4, sigma_z 0.65 mm (I2, I3 of the
  parameter file, I4 neglected): T0.4 already holds it 5 to 6 times above. Prediction for the 0.1 mm step:
  more blow-up than T0.2 (window reaches the 0.9 THz peak, about 9 mOhm).
- Wall stack of the model (IW2D inputs, `FCC_ee_heb_IW_2026_RWPipe_negTest.ipynb`): NEG 150 nm (1e-6 Ohm m),
  Cu 2 mm (1.66e-8), 6 mm insulating gap, thick outer layer (6.89e-7, mu_r 2); relaxation times 0. Above
  about 1 MHz the Cu is thick: NEG and Cu set the wake at the mm scale.

Wall comparison matrix, study 3 (2026-12-25, written before any run; approved by Adnan Ghribi 2026-12-25).
- Question: do the T0.2 blow-up and the missing convergence come from the NEG coating? Like with like: bare
  Cu against NEG on Cu, RW alone and with the other terms, at three smoothings.
- Walls: bare Cu (the model pipe without NEG), NEG on Cu 50, 150, 300 nm; other layers as the model.
- Contents: RW only (longitudinal and dipolar); RW + RF, BPM, bellows (those at 0.4 mm in every cell, CST).
- Smoothing of the RW term 0.4, 0.2, 0.1 mm; WAKE_SLICES 2000, 2000, 8000. N 1e11, seeds 1 to 3, study 3
  settings as the ladder; 2.5e11 later for the cells that matter.
- Cells reused: NEG 150 RW + others at 0.4 (790392 to 790394), 0.2 (821993 to 821995), 0.1 (903531 to 903533).
  Batch 1: bare Cu both contents, NEG 150 RW only (27 jobs). Batch 2: NEG 50 and 300 nm, both contents (36).
- RW wakes, route (a): the two-layer model gives longitudinal and dipolar impedance per metre; times the RW
  length of the model; point-charge wakes on the upstream grid; bunch wakes by the impedance-repo convolution.
  Validation before any table, against the IW2D NEG 150 nm files: (V1) impedance per metre, 1 GHz to 3 THz,
  three planes, within 1 %; (V2) the model point-charge wakes convolved at 0.4 mm against the published
  0.4 mm files, within 1 % of the peak for s <= 198 mm. Failure of V1 or V2: route (a) dropped, IW2D only.
- Cross-check, route (b): IW2D (CERN GitLab IRIS/IW2D, with IRIS/pywit) for the four walls, same layers; the
  route (a) impedance against it within 1 % from 1 GHz to 3 THz. wakis (3D FDTD) cannot mesh a 150 nm layer
  in a 30 mm pipe; it is a candidate for the RF, BPM and bellows terms below 0.4 mm instead.
- Metric: per row, d and e between successive smoothings (0.2 against 0.4, 0.1 against 0.2) for sigma_delta
  and sigma_z, step 7 bounds; across rows at fixed smoothing, bare Cu against NEG. Converged row: 0.1 against
  0.2 within the bound or the seed noise. Equilibria table and plot per row.
- Prediction (before runs): bare Cu converges at a larger smoothing than NEG on Cu; the blow-up grows with
  the NEG thickness.
- Implementation: fcc-impedance `heb-rw-short-bunch-wakes` a088085, `Example/rw_wall_variants.py`, outputs in
  `.../base_30mm/wall_variants/` (README, SHA256SUMS). Dipolar = 2 / (k b^2) times longitudinal with the same
  ac denominator (other denominators miss IW2D by order 1). V1: 4.1e-3 (long), 6.9e-4 (x, y); V2 point charge
  2.7e-3, 2.8e-3; V2 0.4 mm 7.7e-5, 1.5e-5. Pass. Finding: the published NEG 150 nm wakes equal the model
  times the full circumference (90644.836 m) in the three planes; the notebook prints 89144.836 m (bellows
  subtracted) and the file headers say so, but that length gives 0.98345 of the files. The variants use
  90644.836 m (like with like); the RW term of every v23 table carries 1500 m of pipe also counted in the
  bellows wake (1.7 % of the RW term), to report to K. H. Kim.
- IW2D (route b): IRIS/IW2D at f74256a, built on CC (user go 2026-12-25: CC, lxplus, Jean Zay or CRIANN
  first; FLINT on the laptop as fallback). conda-forge env `/pbs/throng/m4cast/environment/env_iw2d` (gsl,
  mpfr, gmp, arb 2.14), clone `cloned_repo/IW2D`, `roundchamber.x` from `Makefile_system_GMP_MPFR`. Inputs:
  the notebook stack (gamma of 20 GeV, 30 mm, length 1 m, Yokoya 1 1 1 0 0), NEG layer changed per wall,
  dropped for bare Cu. Gate (R), before any comparison: the NEG 150 nm run reproduces the published
  `_high.dat` files at the same frequencies within 1e-6 (same code, same inputs); failure stops the check.
  Grids: linear 1 GHz steps from 1 GHz to 3 THz (subset of the published grid), and log 1e8 to 1e14 Hz,
  20 points per decade (outside the V1 band, reported only).
  Result (2026-12-25; `rw_wall_variants.py --iw2d_inputs / --iw2d_check`, outputs in
  `/sps/m4cast/FCCee/scratch/v23_analysis/iw2d_walls`): gate R 3.9e-9 (long), 9.1e-11 (x, y), pass. Model
  against IW2D, 1 GHz to 3 THz, long / x,y: Cu 3.4e-3 / 7.7e-4, 50 nm 3.7e-3 / 5.7e-4, 150 nm 4.1e-3 / 6.9e-4,
  300 nm 4.3e-3 / 7.4e-4: pass, route (a) wakes stand. Outside the band the error passes 1 % above about 5 THz
  (long) and 10 THz (x, y), up to 2.5 and 0.82 at 100 THz, the same for every wall (cause not identified).
  Diagnostic added after the band check: error weighted by the 0.4 / 0.1 mm bunch spectrum below 1.3e-3 for
  every wall and plane. Laptop FLINT not installed (not needed).
- xsuite_heb: `rf_scaling.py --wall {neg150nm,cu,neg50nm,neg300nm} --rw_only`; inputs source `wake_rw_walls`
  (27 files, checked against SHA256SUMS); 21 tables `heb_wake_rf800_ref_<wall>[_rwonly][_rw<s>].csv`, <beta>
  entries in `wake_table.py`. Checks before runs: existing tables rebuilt bit-identical; every table equals the
  model sum; RF + BPM + bellows identical in every table (< 1e-12 of the peak); within each wall loss and kick
  factors of 4 to 0.5 mm bunches agree to 8.9e-6. RW-only factors at a 4 mm bunch against NEG 150 nm:
  longitudinal 0.999 (Cu), 0.998 (50 nm), 1.007 (300 nm); x kick 0.800, 0.867, 1.199.

Impedance investigation repository (user decision 2026-12-25): the study 3 resistive-wall work moved
from the branch heb-rw-short-bunch-wakes of the official budget repository (acc-models/fcc/fcc-impedance) to
gitlab.cern.ch/fcc-ee_collective_effects/heb/impedance_investigations (budget as submodule at 12e8596,
`scripts/`, `data/`). Commits 4689853, 83089a2, a088085, 66005b7 there are b5eb78e, 1df039e, a40c90e, ff28ae6
here; move commit dcd0e7d, outputs byte-identical on rerun. Sources wake_rw_short and wake_rw_walls repointed:
33 files, SHA256 unchanged, tables unchanged. The budget-repository branch is removed after the move.

Study 3, numerical convergence of the wake model: slices, macroparticles, window (design 2026-12-25,
written before the analysis and the runs; user request 2026-12-25: mathematical analysis first, verified by
tracking; no rule is written before both). Full page: Evidence Board, `public/evidence/s3_smoothing.html`.
- Questions. (Q1) Slices: does the error of the wake kick depend only on m = sigma_w / dz (sigma_w the
  smoothing length of the table, dz the slice width), and from which m is the equilibrium converged?
  (Q2) Macroparticles: does the equilibrium depend on the macroparticle count N_mp at fixed smoothing, and
  does the numerical noise in the band of the table scale as 1 / (N_mp sigma_w)? (Q3) Window: which fraction
  of the bunch leaves the fixed slicing window, and what does it change?
- Facts at design time: all wake runs use N_mp = 1e6; window = turn-0 bunch extremes extended by 50 % of
  their span on each side (`--wake_margin 0.5`, about +-38.6 mm, estimate); dz about 0.039 mm at 2000 slices;
  m about 10 (0.4 mm), 5 (0.2 mm), 10 (0.1 mm, 8000 slices). Stored per turn: sigma_e, sigma_z, mean_z,
  centroids, emittances, n_alive; no line-density spectrum, no count outside the window. The x growth onset
  (first turn |centroid| > 10 um) is the same per seed within one turn across smoothing and slice count (41 to
  53 turns).
  xfields 0.25.8, xwakes 0.2.6 (laptop venv; the CC image to be read from the run metadata).
- Phase M, analysis (laptop, before any run; every result labelled derived):
  M1 Source of the installed xfields / xwakes: charge deposition into slices, interpolation of the slice kick
  to the particles, convolution method, treatment of particles outside the window.
  M2 Slice error: transfer function of M1 times the table spectrum Z(k) exp(-(k sigma_w)^2 / 2); relative
  error of the effective impedance in the band, eps(m, sigma_w), for m 2.5, 5, 10, 20 and sigma_w 0.4, 0.2,
  0.1 mm, on the tables of the runs (NEG 150 nm with others; the wall matrix tables reported).
  M3 Link to the observable: above the microwave threshold, the Keil-Schnell / Boussard criterion with
  sigma_z proportional to sigma_delta gives sigma_delta proportional to (N |Z/n|_eff)^(1/3). Derivation
  written, then checked on the existing runs (1e11 and 2.5e11, T0.4 and T0.2, the grid of study 3) before
  use; prediction d sigma_delta / sigma_delta = eps / 3 per step in m. If the check fails, M3 is dropped and
  phase T stands without a predicted magnitude.
  M4 Noise: shot noise of the line density, 1 / N_mp per mode (white), times the M1 transfer function;
  in-band noise proportional to 1 / (N_mp sigma_w). Predictions: above threshold the equilibrium does not
  depend on N_mp; the growth onset moves by ln(N2 / N1) / (2 Gamma) turns, Gamma fitted on the growth phase
  of the existing runs.
  M5 Window: fraction of the bunch outside the window at the measured equilibrium sigma_z (Gaussian
  estimate first: at 2.5e11, T0.2, sigma_z reaches 15 to 16 mm in the first 10000 turns and settles near
  10 mm; against +-38.6 mm a Gaussian leaves about 1 % at 15 mm, about 1e-4 at 10 mm), and its effect on the
  kick from M1.
  The predictions (numbers) are added to this entry before phase T is submitted.
- Phase M, run 2026-12-25 on CC in the run image (fccee_sim-a3159ab22c7b.sif), job 907059, script
  `/sps/m4cast/FCCee/scratch/v23_analysis/s3conv/s3conv_m.py` (user: not on the laptop).
  M1 result (source of xfields 0.25.8 / xwakes 0.2.6, copied to `s3conv/m1_source`): charge to the nearest
  slice (`floor((zeta - z_min) / dz)`); table linearly interpolated at the slice-centre spacing, no average
  over a slice, half value within dz / 2 of the table ends, zero outside; FFT convolution; each particle takes
  the value of its slice; particles outside the window have slice index -1: they neither source nor receive
  the wake (not lost). For a ripple e^{ikz}: response sinc^2(k dz / 2) from deposit and gather (derived),
  times sinc^2(k ds / 2) from the linear table interpolation, aliasing neglected.
  Finding (source and inputs): every table is on the 0.030 mm grid of the upstream total wake
  (`rf_scaling.common_grid`, `W_total_long.txt`), including the 0.2 and 0.1 mm tables whose RW sources are on
  0.003 mm. 0.1 mm: 3.3 grid points per sigma_w; table term at k = 1 / sigma_w about 7.5e-3, against 8.3e-4
  for 8000 slices (derived). The table grid, not the slice count, limits the 0.1 mm runs. M2 measures it with
  a reference table on 0.003 mm.
  M3 criterion, fixed before computing: C = sigma_delta^2 sigma_z / (N |Z/n|_eff), |Z/n|_eff the mode-0
  effective impedance (`rf_scaling.effective_impedance`) at the equilibrium sigma_z; accepted if C agrees
  within +-25 % across the four groups (0.4 / 0.2 mm, 1e11 / 2.5e11), else M3 dropped. Expected weak: the
  mode-0 weight sees the bunch spectrum, where the 0.4 and 0.2 mm tables agree to 9e-6.
  M5 window: cuts estimated at +-9.62 sigma_z0 (37.9 mm; range 9.4 to 10.0 sigma_z0) around the turn-0
  centre (extremes not stored); counts from the final checkpoints (1e6 particles).
  Results (job 907059, 1 min 06 s; log and figure `s3conv/s3conv_m.{log,png}`):
  M2 (response error to a density ripple at k, against 0.003 mm table and 40 slices per sigma_w; instrument
  floor about 5e-4): emulation follows sinc^2(k dz / 2) sinc^2(k ds / 2) within about 10 % above the floor.
  With the 0.003 mm table the error depends on m only: at k sigma_w = 1, m 2.5: 1.35e-2 / 1.31e-2 / 1.34e-2,
  m 5: 3.5e-3 / 3.2e-3 / 3.4e-3 (0.4 / 0.2 / 0.1 mm). With the production 0.030 mm table, 0.1 mm stays at
  7.5e-3 (m 10) and 7.7e-3 (m 20) at k sigma_w = 1, 2.9e-2 at 2: the table grid sets the error; at 0.2 mm,
  m 5: 4.9e-3 (table) against 3.2e-3 (fine table). Residual inside a slice (each particle takes the slice
  value): k dz / sqrt(12), 0.11 / 0.057 / 0.030 / 0.017 for m 2.5 / 5 / 10 / 20 at k sigma_w = 1, as derived.
  M3: C = 5.1e-19, 1.2e-18, 2.4e-18, 2.5e-18 (0.4 mm 1e11, 2.5e11; 0.2 mm 1e11, 2.5e11); max deviation 0.69,
  rejected, M3 dropped: phase T has no predicted sigma_delta magnitude. The equilibria sit far above the
  Boussard threshold with the mode-0 impedance (1.4 to 13 mOhm against 44 to 86 mOhm).
  M4: noise kick / coherent kick (rms, core, one pass), emulated against multinomial variance, agree within
  10 %, both as N_mp^-1/2: at 1e6, 1.1e-2 (0.4 mm, 2000 slices), 2.6e-2 (0.2 mm, 2000), 1.1e-1 (0.1 mm,
  8000). Var K = (1 / N_mp) integral W(s)^2 lambda(z + s) ds (derived), independent of dz once W is resolved:
  it follows the integral of W^2 of each table. The design statement (in-band noise as 1 / (N_mp sigma_w),
  sqrt(2) per halving) fails: measured 2.7 (0.4 to 0.2 mm) and 4.05 (0.2 to 0.1 mm). The 0.4 mm noise level
  at 0.1 mm needs about 1.2e8 macroparticles, the 0.2 mm level about 1.6e7. x growth rate per turn: 0.076 to
  0.085 at 1e11, 0.136 to 0.163 at 2.5e11, the same for both tables; predicted onset shift 1e6 -> 4e6:
  8 to 9 turns at 1e11, 4 to 5 at 2.5e11 (seed spread of the onset 41 to 53 turns: underpowered with 3 seeds).
  M5: 1e11: Gaussian estimate below 1e-5 at all turns, 0 counted. 2.5e11: counted at the final checkpoint
  4e-6 to 1.9e-4 (0.2 mm) and 0 (0.4 mm); the Gaussian estimate at the same turn is 10 to 300 times larger
  (lighter tails than a Gaussian). Gaussian estimate along the run, an upper bound: up to 0.10 (0.4 mm) and
  0.18 (0.2 mm) in the first 1000 turns, where sigma_z and mean_z swing.
- Consequences for phase T (proposed, user decision before submission):
  T1 (b) fails by construction with the production tables (table grid at 0.1 mm); the m-only test needs
  tables on the 0.003 mm grid. Proposal: T1 with 0.003 mm tables (study inputs), the production-table runs as
  a second arm. T2 unchanged (noise 11 % at 0.1 mm and 1e6). T3 unchanged (window transient at 2.5e11).
  Candidate KNOWN_ISSUES: wake tables on the 0.030 mm grid filter the 0.1 mm resistive wall (7.5e-3 at
  k = 1 / sigma_w, 2.9e-2 at 2 / sigma_w); fix: tables on the source grid; benchmark and approval first.
- User decisions 2026-12-25 (after phase M): T1 revised with fine-grid tables (yes); KNOWN_ISSUES 41 opened with
  its benchmark (yes); T2 and T3 submitted now, as designed (yes).
  T1 revised (written before any T1 run): tables `heb_wake_rf800_ref_rw0.2_grw.csv` and `_rw0.1_grw.csv`
  (`rf_scaling.py --grid rw`, the RW source grid, 0.003 mm). sigma_w 0.2 mm: 1000, 2000, 4000, 8000 slices (m about
  2.6, 5.3, 10.5, 21); sigma_w 0.1 mm: 4000, 8000 (m 5.3, 10.5); 1e11, seeds 1 to 3: 18 jobs. Pass as written: (a)
  the difference between successive m falls with m and is within e from m 5 to 10 at both sigma_w; (b) at equal m,
  the 0.2 and 0.1 mm differences agree within e. Second arm, production tables (existing): 0.2 mm 2000, 4000
  (821993 to 821995, 849874 to 849876); 0.1 mm 8000 (903531 to 903533). KNOWN_ISSUES 41 benchmark from the same
  runs: fine-grid against production table at equal slices (0.2 mm 2000, 4000; 0.1 mm 8000), d and e of
  sigma_delta and sigma_z, reported; the fix (default grid rw) and its tag on user approval.
  Implementation: `rf_scaling.py --grid {upstream,rw}` (default upstream: existing tables rebuilt bit-identical);
  fine tables equal the production tables at the upstream points to 4e-16 of the peak, factors 4 to 0.5 mm to 7e-6;
  <beta> entries in `wake_table.py`. `submit_tmci.sh` passes WAKE_MARGIN to `--wake_margin` (T3).
  T2 and T3 as designed: T2 0.1 mm production table, 8000 slices, PARTICLES 2.5e5 and 4e6, seeds 1 to 3 (6 jobs,
  36 h and 96 h); T3 2.5e11, 0.2 mm production table, WAKE_MARGIN 1.5, 4000 slices, seeds 1 to 3 (3 jobs, 24 h).
  Submitted 2026-12-25 from the CC worktree xsuite_heb.v23-conv (159af6d): T2 2.5e5 CC 907253 to 907255, 4e6 907256 to
  907258; T3 907259 to 907261 (config: wake_margin 1.5, 4000 slices). T1 prepared, not submitted (user go).
  2026-12-26: T2 2.5e5 done (907253 to 907255, 1.9 to 3.5 h, 19 to 29 GB). T2 4e6 killed out of memory at the
  first tracked turn (64 GB, about 11 kB per macroparticle from 1e6 at 31.6 GB, 821996); resubmitted unchanged
  but for 128 GB: CC 908439, 908440, 908442 (159af6d).
- 0.1 mm step, result (2026-12-26; `v23_analysis/s3wake/rw01`: rw01.py, rw01.log, s3_rw01_20261226.png).
  d = T0.1 / T0.2 - 1 (e): 1e11 sigma_delta +40.2 % (0.28), sigma_z +34.6 % (0.24), emit_x -24.8 % (50,
  underpowered), emit_y -2.3 % (8.8); 2.5e11 sigma_delta +64.7 % (6.8), sigma_z +61.0 % (5.9), emit_x -2.3 %
  (5.0), emit_y +3.4 % (2.3). FAIL as written. x growth onsets unchanged (43, 41, 53; 22, 20, 26).
- Window count at the last checkpoint (`window.py`, checkpoint.npz, cuts from the job log): T0.1 2.5e11 1.5 to
  1.8 % of the particles outside the cuts (sigma_z 15.4 mm against cuts near +-38 mm); T0.2 2.5e11 5e-6 to
  8e-5; 1e11 none for both tables. The T0.1 2.5e11 cell is window-limited (no wake kick for those particles):
  not a valid convergence cell until T3 and a wider window.
- T2 partial, 1e11, T0.1, 8000 slices (`v23_analysis/s3conv/t2`: t2_partial.py, t2_partial.log,
  s3_t2_partial_20261226.png): 2.5e5 against 1e6 macroparticles, sigma_delta +58.0 % (e 0.21), sigma_z
  +57.1 % (0.20). The 1e6 T0.1 result is not converged in macroparticles: shot-noise heating, as M4 sized
  (noise per kick 11 % at 0.1 mm and 1e6). The 1e11 FAIL of the 0.1 mm step therefore does not separate
  physics from noise. Rivals for the T0.1 - T0.2 gap at 1e11: (a) RW wake physics below 0.2 mm; (d) shot-noise
  heating, larger at 0.1 mm (M4: 11 % against 2.6 % per kick at 0.2 mm). The same rival (d) applies to the
  0.4 to 0.2 mm ladder step (M4: 1.1 % against 2.6 %), not tested by the 4000-slice check, which kept N.
- Prediction for the 4e6 runs, written before their results: with heating proportional to 1/N added in
  quadrature (an assumption, two points), sigma_delta^2 = 2.275e-6 + 2.264/N, so sigma_delta 1.69e-3 at
  4e6 and 1.51e-3 at N infinite (T0.2 at 1e6: 1.52e-3). If 4e6 lands within 3 % of 1.69e-3, rival (d)
  explains the whole 1e11 gap and the next test is N at 0.2 mm (the ladder step 0.4 to 0.2). If 4e6 stays
  near 2.1e-3 or the trend bends, (a) keeps part of the gap.
- Wall matrix batch 1 (CC 904510 to 904536, 27 of 27 completed), reading of the finished rows (2026-12-26;
  `v23_analysis/s3wake/walls`: walls.py, walls_batch1.log, s3_walls_batch1_20261226.png). 1e11, sigma_delta
  [1e-3] at 0.4 / 0.2 / 0.1 mm: bare Cu + others 0.98 / 1.02 / 1.10; NEG 150 + others 0.72 / 1.52 / 2.13; NEG
  150 RW only 0.67 / 1.22 / 2.09; bare Cu RW only 0.75 / 0.60 / 0.75. Steps 0.1 / 0.2 (e): Cu + others +8.0 %
  (1.2), NEG 150 + others +40.2 % (0.28), NEG 150 RW only +71.4 % (0.17), Cu RW only +25.7 % (0.36). No row
  converged by the written bound. The NEG rows grow most, with or without RF, BPM and bellows: the growth comes
  with the NEG RW term. At 0.2 and 0.1 mm the NEG rows sit on a quiet plateau, equal across seeds; at 0.4 mm
  they show sawtooth bursts. Rival (d) is not separated: shot noise per kick scales with the integral of W^2
  times the line density, larger for the sharper NEG wake.
- Wall matrix batch 2 (CC 906020 to 906055, 36 of 36 completed; walls.log, s3_walls_20261226.png, full
  matrix). sigma_delta [1e-3] at 0.4 / 0.2 / 0.1 mm: NEG 50 + others 1.01 / 1.08 / 1.52; NEG 300 + others
  1.39 / 1.89 / 3.21; NEG 50 RW only 0.56 / 0.82 / 1.09; NEG 300 RW only 1.14 / 1.60 / 3.17. Steps 0.1 / 0.2
  (e): +40.7 % (2.7), +69.8 % (5.4), +33.2 % (0.69), +99.0 % (0.20). No row converged. At 0.1 and 0.2 mm the
  blow-up grows with the NEG thickness (RW only, 0.1 mm: Cu 0.75, 50 nm 1.09, 150 nm 2.09, 300 nm 3.17), as
  predicted before the runs; at 0.4 mm the order is not monotonic (with others: Cu 0.98, 50 nm 1.01, 150 nm
  0.72, 300 nm 1.39). NEG 300 nm at 0.1 mm reaches sigma_z 12.7 to 12.9 mm with 0.11 to 0.14 % of the
  particles outside the cuts (window.py): window-affected. Rival (d) still not separated: the thicker the
  NEG, the larger both the wake and its shot noise.

Shot noise against wake physics, study 3 (2026-12-26, written before any run or computation; approved by
Adnan Ghribi 2026-12-26: "ok go", with "investigate and solve the encountered issues").
- Question: is the growth of the equilibrium with sharper RW smoothing (ladder, 0.1 mm step, wall matrix) a
  physical effect of the wake model, or heating by the macroparticle shot noise of the wake kick?
- H, calculation (no CPU): white-noise diffusion. Per turn the wake kick of a particle carries a random part of
  variance s_K^2 (phase M M4: noise per rms kick at 1e6 macroparticles 1.1e-2, 2.6e-2, 1.1e-1 at 0.4, 0.2,
  0.1 mm, proportional to 1/N), so the energy spread gains D = s_K^2 per turn and the equilibrium
  sigma_delta^2 rises by D tau / 2 (tau: longitudinal amplitude damping time in turns, parameter table).
  Inputs: M4 noise from `s3conv_m.py`, rms kick from the wake and the equilibrium bunch of each run,
  tau from the table. Prediction per cell: Delta sigma_delta^2(N). Check against T2 (0.1 mm, 2.5e5 and 1e6,
  difference 6.8e-6 in sigma_delta^2): within a factor 1.5 supports white noise. A larger measured heating
  points to noise correlated over turns (a particle stays near the same slice for many turns), which the white
  estimate undercounts; a smaller one rules (d) out as the main term.
- N0.2, runs (CC, from the worktree `xsuite_heb.v23-conv` at 159af6d, the code of the existing 1e6 runs; window
  from the turn-0 extremes, so it widens with N by about 7 % from 2.5e5 to 4e6, bounded by B42b): T0.2, 2000
  slices, 1e11, seeds 1 to 3, N 2.5e5 (3 jobs, 64 GB, 12 h) and 4e6 (3 jobs, 128 GB, 60 h). T0.4, 2000 slices,
  1e11, seeds 1 to 3, N 2.5e5 (3 jobs, 64 GB, 12 h). Against 1e6: 821993 to 821995 (T0.2), 790392 to 790394
  (T0.4). Metric: sigma_delta, sigma_z, mean of the last 2000 turns; per table the line sigma_delta^2 = a +
  b / N through the N points. Pass (converged in N at 1e6): b / 1e6 below 3 % of a and 2.5e5 within e of 1e6
  for T0.4. Outcome for the ladder step 0.4 to 0.2 mm: physical when both tables pass and the gap between
  their a stays beyond e; numerical when the gap closes in a.
- Window, fix of KNOWN_ISSUES 42 (code on v23): window +-10 sigma_z of the matched bunch, `bunch/f_out_window`.
  B42a, smoke (CC, 300 turns): T0.1, 2.5e11, seed 1, 1e6, 8000 slices: log window +-39.43 mm, `f_out_window`
  present with 300 turns, memory check passed; same at 32 GB: refused before the setup with the 43 message.
  B42b, equivalence (CC, 61000 turns): T0.2, 1e11, 2000 slices, 1e6, seeds 1 to 3, against 821993 to 821995.
  Pass: sigma_delta, sigma_z within the step 7 bounds or e; f_out_window 0. B42c, wide window (CC): T0.1,
  2.5e11, 1e6, WAKE_WINDOW 20 with 16000 slices (slice width 9.9 um, old 9.6 um at 8000 over about 77 mm),
  seeds 1 to 3, against 903534 to 903536. Pass for the fix: f_out_window below 1e-4 at every turn. Reported:
  d of sigma_delta and sigma_z; beyond e, the old 2.5e11 cell of the 0.1 mm step is set aside. Approval and
  tag after B42a to B42c.
- 43 (code on v23): `check_monitor_memory`, checked locally on the four measured cases; on CC by B42a.
- H result (2026-12-26; CC 909897, `v23_analysis/s3conv/h`: h_calc.py, h_calc.log; tau 15245 turns). rms
  wake kick and rms noise per turn at 1e6 (delta): 0.4 mm 4.2e-4, 4.5e-6; 0.2 mm 3.0e-4, 1.0e-5; 0.1 mm 2.4e-4,
  3.4e-5; noise scales as N^-1/2 (ratio 1.91 to 1.94 per factor 4). Check as written: predicted T2 difference
  2.38e-5 against 6.8e-6 measured, ratio 0.29: outside the factor 1.5, white model as written not supported.
  The reading written for a smaller measured value ("rules (d) out as the main term") does not hold: T2 measures
  the N dependence directly (+58 %).
- Surprise, documented after the result: the design formula sigma_delta^2 += D tau / 2 is the one-dimensional
  result. With synchrotron rotation a kick in delta is shared between delta and z: <J> grows by D / 2 per turn
  and damps at 2 / tau, so sigma_delta^2 += D tau / 4. Corrected ratio 0.57, still outside the factor 1.5:
  the white estimate over-predicts the 0.1 mm heating by about 1.8 (cause not identified; the response of the
  turbulent bunch is not that of a linear damped oscillator). Exploratory (h_incoh.py, split chosen after
  the result): the noise is incoherent, its bunch mean and linear trend carry below 1 % of its variance.
- H reading, with tau / 4 (an upper estimate, given the 0.1 mm over-prediction): noise heating at 1e6 adds to
  sigma_delta^2 4.4e-6 at 0.1 mm (the whole 4.5e-6 measured), 3.9e-7 at 0.2 mm (17 % of 2.3e-6, sigma_delta
  bias about 8 %), 7.5e-8 at 0.4 mm (14 % of 5.2e-7, about 7 %). Noise of this size can carry the 0.1 to 0.2 mm
  gap (+40 %) but not the 0.4 to 0.2 mm gap (+110 %). N0.2 tests the 0.2 and 0.4 mm part by tracking.
- B42a PASS (CC 909891, 24 min; 909892): log window +-39.43 mm; `f_out_window` 300 turns; memory check passed
  at 64 GB; at 32 GB refused in 10 s with the 43 message. The warning fired: up to 5.3 % of the particles
  outside the window from turn 11 to 291 (3e-6 at turn 299).
- Finding from B42a: at 2.5e11 the bunch centroid makes a large synchrotron oscillation after injection.
  The matched bunch starts at zeta 0, the wake moves its stable point toward the head (late mean_z 7.0 mm at
  0.1 mm, 9.7 mm at 0.2 mm), and mean_z swings to +27 to +28 mm in the first 2000 turns (903534, 821996, and
  909891); mean_z + 3 sigma_z reaches 56 to 66 mm, beyond the +-38 mm windows of every 2.5e11 run. At 1e11
  mean_z peaks at 13 to 14 mm and mean_z + 3 sigma_z at 31 mm (903531, 821993): inside. The early 2.5e11
  dynamics of all study 3 runs had particles without wake kick; B42c (+-79 mm) and T3 measure the effect.
- B42b and B42c submitted (worktree v23-win, 35be91d): B42b CC 910084 to 910086, B42c 910087 to 910089.
- T3 PASS on the written criterion (907259 to 907261 against 821996 to 821998; windows +-76 mm against
  +-38 mm from the logs; bunch edge max 60 to 65 mm, inside the +-76 mm windows): last 2000 turns, d (e)
  emit_x +15.0 % (18.2 %), emit_y +0.02 % (1.6 %), sigma_delta -0.33 % (7.8 %), sigma_z -0.21 % (6.8 %).
  Underpowered: e is set by the 2.5e11 seed spread and is 15 to 30 times the step 7 bounds, so a late window
  bias below about 8 % on sigma_delta is not excluded. Exploratory (turn range chosen after the plot): over
  turns 2000 to 15000 sigma_delta is 3.04 to 3.16e-3 at +-38 mm and 2.58 to 2.69e-3 at +-76 mm (seeds
  separated), peak emit_x 429 to 549 nm against 372 to 390 nm. The narrow window changes the injection
  transient; the late state agrees within e. Figure s3_t3_20261226.png (scratch s3conv/t3/t3.py).
- Issue 44 design (2026-12-26, user: "it becomes an issue that needs understanding"; written before any
  computation). Question: why does the centroid oscillate after injection (2.5e11, 0.2 mm table: -5.7 to
  +27.7 mm, late 9.7 mm), and does the model say anything physical with it?
  Rivals. H1 wake energy loss: the RF must supply U0 + U_w, U_w = k_loss(lambda) N e, so the stable point
  moves to zeta_s = [asin((U0 + U_w) / V) - asin(U0 / V)] / k_rf (xtrack 0.98.12 LineSegmentMap: gain
  V sin(lag - k_rf zeta), lag = 180 deg - asin(U0 / V); zeta_s > 0, toward the head, for a loss); the bunch
  starts at 0 and oscillates around zeta_s. H1b, a refinement: k_loss falls as the bunch lengthens in the
  first turns, so zeta_s moves during the first oscillation (the swing below 0 at -5.7 mm needs a moving
  centre or a non-rigid bunch: a rigid bunch started at rest at 0 in a fixed well does not pass 0). H2 lag
  offset: the map lag and the map energy loss disagree, offset without wake. H3 wake sign: a sign error
  gives zeta_s < 0 (observed > 0: contradicts unless the loss factor is negative).
  Checks, no new runs. C1 (H1, late): k_loss from the 0.2 and 0.1 mm tables with the final particle
  distribution of the run (checkpoint.npz zeta, CC), U_w, zeta_s, against mean_z of the last 2000 turns, at
  1e11 and 2.5e11 (821993, 821996, 903531, 903534). Pass: within 5 % or 0.3 mm (histogram and finite-N
  error; the RF nonlinearity is in the formula). Fail: H1 does not hold as stated. C2 (H1b, early): k_loss
  of the matched Gaussian (sigma_z 3.943 mm) gives zeta_s0; the first turns of mean_z (start at rest:
  mean_z(t) = zeta_s0 (1 - cos 2 pi Qs t) while the bunch is short) against it, reported. C3 (H2): mean_z of
  a map run without wake, current lag, against 0 within 0.1 mm.
  Then, reported to the user before any change: whether the matched start at zeta 0 is the intended model
  (operation sets the injection phase on the beam), and the fix options (start at zeta_s0, or keep it as a
  named injection error).
- Issue 44 result (scratch s3conv/i44: c1c2.py, fig44.py, s3_i44_20261226.png). Deviation from the design:
  the last checkpoints are at turns 46000 to 54400, not 61000; mean_z compared over the 1000 turns before
  each checkpoint (the last 2000 turns also given). C1 PASS, H1 holds: zeta_s from U_w against mean_z, 0.2 mm
  1e11 5.17 / 5.17 mm (last 2000: 5.17), 0.2 mm 2.5e11 10.25 / 10.36 (9.73), 0.1 mm 1e11 4.16 / 4.22 (4.21),
  0.1 mm 2.5e11 6.83 / 7.01 (7.02); largest gap 0.18 mm (2.6 %). U_w 5.55, 10.97, 4.48, 7.33 MeV per turn
  (k_loss 347, 274, 279, 183 V/pC at sigma_z 6.2, 9.4, 8.4, 15.4 mm), 3.4 to 8.4 times U0 1.31 MeV. C3
  PASS, H2 excluded: no-wake map run 790378, mean_z 0.000 mm (spread 0.023 mm, 20000 particles). H3
  contradicted: zeta_s > 0 and k_loss > 0, as a loss gives. C2, reported: the matched Gaussian loses 8.39
  MeV (1e11) and 20.9 MeV (2.5e11), zeta_s0 7.8 and 19.9 mm; a rigid start at rest would swing 0 to 15.6 and
  0 to 39.8 mm. Observed 0 to 13.5 and -5.7 to 27.7 mm: sigma_z doubles in the first 10 turns at 2.5e11
  (3.9 to 8 mm), k_loss falls, the centre moves from 19.9 to about 11 mm during the first swing, and the
  centroid overshoots below 0 (H1b, qualitative). The oscillation is barely damped over 150 turns.
  Reading: the transient is the bunch started at the stable point without wake, in a ring where the wake
  takes 3 to 16 times the radiation loss. The new window (+-10 sigma_z, +-39 mm, fix 42) does not contain
  it at 2.5e11 (head 56 to 70 mm). Magnitude of k_loss not checked against the impedance model's own loss
  factors [UNVERIFIED].
- Issue 44 fix design (2026-12-26, user: option 1, Haissinski start; injection errors to be studied later, so
  the start must keep them; written before any code or run).
  Model. Per turn on the map: dz = -eta C delta, d(delta) = F(z) / E, F(z) = V sin(a + k_rf z) - U0 +
  dE_w(z; lambda) (xtrack 0.98.12 nonlinear RF, a = asin(U0 / V); dE_w the energy change from the wake of
  the bunch itself, < 0 for a loss). Stationary solution with delta Gaussian of rms sigma_delta (the
  matched bunch's, BUNCH_LENGTH_INJECTION fixed through it: sigma_z0^2 = E eta C sigma_delta^2 / (V k_rf
  cos a), 3.943 mm at sigma_delta 1e-3): lambda(z) = K exp(-int_0^z F(z') dz' / (E eta C sigma_delta^2)),
  solved by damped fixed-point iteration on a grid, dE_w from the production table by direct convolution
  (same columns, same <beta> weighting and sign as `read_wake_table`; checked against one pass of the
  xwakes element). Particles: z by inverse CDF of lambda, delta Gaussian, transverse as `matched`.
  Surface (built once): `--bunch equilibrium` next to matched and unmatched; `--jitter_l` and `--jitter_t`
  stay injection errors and apply on top of any start, so an injection error is measured from the
  equilibrium. The longitudinal jitter amplitude is taken in units of the configured sigma_z (today the
  std of the generated bunch: seed dependent, same class as 42; changed in the same commit). An energy
  offset at injection is not offered today (question to the user for the injection studies).
  Benchmarks. B44a solver (laptop, no tracking): (i) no wake: sigma_z within 0.5 % of the matched bunch
  (nonlinear RF), mean 0 within 1 um; (ii) with wake: residual of the fixed point < 1e-8, grid halved
  changes mean and rms by < 0.5 %; (iii) dE_w from the convolution against the xwakes element on the
  same bunch, mean loss within 1 %; (iv) the solver mean against zeta_s of its own lambda (C1 formula)
  within 0.05 mm. If no solution converges at 2.5e11 (beyond the microwave threshold a static solution
  may not exist), reported before any tracking. B44b tracking (CC, map, 0.2 mm table, 1e6, seeds 1 to 3,
  1e11 and 2.5e11, 2000 turns, 6 jobs): centroid amplitude over turns 0 to 150 (max - min of mean_z, half)
  against the matched start (6.7 and 16.7 mm). Pass: below 10 % of it. Reported: sigma_z over the first
  100 turns, f_out_window. B44c injection error (map, 1e10, equilibrium + jitter_l 1): centroid amplitude
  over turns 0 to 150 equal to sigma_z within 5 %, oscillating around the equilibrium mean. After the
  passes: the late state of 61000-turn runs started from equilibrium against the matched-start runs
  (separate go: decides whether earlier results carry a start bias); the window of fix 42 rechecked.
- B44a prototype (scratch s3conv/i44: haissinski_proto.py, b44a_check.py, fig_b44a.py, s3_b44a_20261226.png;
  0.2 mm table, sigma_delta 1e-3, grid +-80 mm). Change from the design, before the result: dE_w from one
  pass of the production xwakes element over one macroparticle per grid point (weight N lambda dz) in
  place of an own convolution, so the convention is the tracking one; (iii) then compares with a sampled
  bunch. Results: (i) no wake sigma_z 3.9474 mm (+0.11 %, pass); mean 2.68 um, FAIL of the 1 um criterion,
  found after the result: the nonlinear RF gives <z> = k tan(a) sigma_z^2 / 2 = 2.66 um (derived), so the
  criterion was wrong, not the solver. (ii) residual < 1e-8 in 44 to 53 iterations; 8000 points against
  4000: mean and rms equal to 1 um (pass). (iii) sampled 1e6-particle pass, run window and slices: U_w
  within 0.02 % (pass). (iv) mean against zeta_s of its own lambda: 1e10 0.762 / 0.757, 1e11 6.505 / 6.481,
  2.5e11 14.076 / 14.004 mm, FAIL at 2.5e11 (0.072 mm > 0.05), found after the result: the C1 formula
  takes the RF at the mean, <sin(a + k z)> = sin(a + k m) exp(-k^2 sigma^2 / 2) for a Gaussian gives
  0.077 mm at sigma_z 5.9 mm (derived); the same term (0.14 mm at 9.4 mm) accounts for the C1 residuals
  (+0.11, +0.18 mm). The exact check, stationary average force zero, <V sin(a + k z) - U0> = U_w over
  lambda: within 3.4e-6 at the three intensities. Solutions: 1e10 mean 0.76 mm rms 4.04 mm; 1e11 6.50 /
  4.85 mm, U_w 6.96 MeV; 2.5e11 14.08 / 5.94 mm, U_w 14.9 MeV, head (1e-6 quantile) 29.9 mm. Steep head,
  long tail, as a loss-dominated wake gives. A static solution converges at 2.5e11 at sigma_delta 1e-3.
- Prior art (searched GitHub 2026-12-26): pyAT `at.collective.haissinski` (Warnock and Bane, PRAB 21,
  124401 (2018), linear RF, parameters from an AT ring), BLonD, SantiagoM1227/ML4CollEffects (Haissinski
  with wake, ML data); nothing in the xsuite organisation (code and issues). Kept the own solver: it uses
  the production wake element and the nonlinear map RF; pyAT proposed as an independent cross-check.
  User 2026-12-26: once tested and approved here, suggest it upstream (xtrack or xwakes).
- User 2026-12-26: yes to the implementation with B44b and B44c, the pyAT cross-check, and an energy offset
  at injection built now; compare the BLonD, pyAT and ML4CollEffects solvers with ours (pros and cons).
- Solver comparison design (written before any install or run).
  Question: which Haissinski solver serves the equilibrium start (and an upstream proposal), and at what
  accuracy, robustness and cost. Candidates: ours (s3conv/i44/haissinski_proto.py), pyAT
  `at.collective.haissinski` (latest PyPI release), BLonD (its potential-well matching with induced
  voltage, latest PyPI release), SantiagoM1227/ML4CollEffects (its numerical solver and its surrogate, at
  the current commit). Versions and commits recorded.
  Qualitative, from the source: method; RF model (linear, nonlinear, harmonics); wake input (wake function
  table, impedance, analytic); free sigma_delta or radiation equilibrium only; energy loss and stable-point
  shift included or not; convergence control; tests; license; activity (last release, last commit); fit to
  an Xsuite run (inputs, units, conventions).
  Quantitative, same cases for every code, our HEB parameters, sigma_delta 1e-3. Case A, analytic: a
  resistive wake (local induced voltage) has the closed form exp(-c Lambda(x)) = 1 - c K sqrt(pi / 2)
  (1 + erf(x / sqrt 2)), K = (1 - exp(-c)) / (c sqrt(2 pi)), in units of the natural bunch length (derived
  2026-12-26, to be rechecked in the report), approximated in each code by a narrow kernel; tolerance set
  from the kernel width (bias estimate written before running). Case B, production 0.2 mm table at 1e10,
  1e11, 2.5e11, plus 5e11 for robustness. Codes with linear RF are compared with ours in a linear-RF mode,
  so the RF model and the solver are separated. Metrics: mean, rms, max |d lambda| / max lambda against
  ours, the stationary energy balance residual, iterations, wall time. Acceptance for a solver to count as
  a cross-check: mean and rms within 1 % of ours at 1e10 and 1e11 (same RF model). A disagreement is a
  finding, explained before any choice. Output: table, figure, report entry on the study 3 page.
- Fix 44 committed (6ac7500): `--bunch equilibrium`, `_classes/haissinski.py`, `--jitter_d`, jitter_l in the
  configured sigma_z, summaries tag 44; `tests/test_haissinski.py` PASS (table sigma_z0 4.000 mm: rms +0.11 %,
  nonlinear-RF mean 2.75 um against 2.74 um derived, balance 2e-6, charge sign 0, sampled bunch, one-pass
  loss +0.18 %). B44b and B44c submitted (worktree v23-eq, 6ac7500; 2 h, 64 GB, sized from 821996): B44b CC
  913974 to 913976 (1e11, seeds 1 to 3), 913977 to 913979 (2.5e11); B44c 913980 to 913982 (1e10, jitter_l 1,
  seeds 1 to 3; seeds not fixed in the design, 3 chosen as B44b). Matched-start references 821993 to 821998.
- B44 results (scratch s3conv/b44: b44.py, s3_b44_20261226.png). Job logs: equilibrium mean and rms as B44a
  (1e10 0.762 / 4.039, 1e11 6.508 / 4.854, 2.5e11 14.082 / 5.936 mm). B44c PASS: amplitude 3.949, 3.954,
  3.959 mm (+0.16 to +0.41 % of 3.943), centre 0.756 mm (equilibrium 0.762). B44b 1e11 PASS: amplitude 0.16
  to 0.21 mm against 7.42 to 7.47 matched (2.9 %); sigma_z 4.78 to 4.93 mm over turns 0 to 100 (matched 3.95
  to 5.44). B44b 2.5e11 FAIL: 2.32 to 2.85 mm against 16.9 to 17.5 (16.9 %, limit 10 %). The bunch stays at
  the equilibrium (mean 14.08 mm, flat) for about 25 turns, then sigma_z grows from 5.9 to 7.7 mm within 100
  turns and the centroid oscillation grows with it (mean over turns 0 to 150 12.25 mm, late 10.3 mm).
  Reading, a proposal: the static solution exists at 2.5e11 but is unstable (microwave); as the bunch
  lengthens the wake loss falls and the stable point moves, which drives the remaining centroid motion.
  Rival: a wrong equilibrium would oscillate from turn 0; the 25 flat turns contradict it. Not tested: a
  growth rate from a Vlasov or a lower-noise run. f_out_window at 2.5e11: 0 over turns 0 to 150, then up to
  1.0e-3 to 9.8e-3 by turn 1358 to 1973 (the lengthened bunch passes +-39 mm): the default window of fix 42
  is too narrow at 2.5e11 whatever the start. 1e11: 0.
- User 2026-12-26: fix 44 accepted as it stands (the 2.5e11 residual is the instability, no change of the
  criterion); a wider or bunch-length-following window for 42 agreed. Both wait for the benchmarks still
  running (solver comparison, B42b, B42c) before any further implementation or tag.
- Solver comparison result (scratch s3conv/i44/compare: RESULTS.md, DESIGN_NOTES.md, metrics.json,
  validate.json, s3_hcompare_20261226.png). ML4CollEffects has no own Haissinski solver: its data come from
  pycolleff (lnls-fac/collective_effects, MIT, v1.1.0, commit 3b6e244), compared in its place; the ML parts
  judged from the source (stale pycolleff API, np.trapz, profiles after three relaxation steps on SIRIUS,
  not equilibria; .pt checkpoints not loaded). Case B against ours (0.2 mm table): pycolleff within 0.03,
  0.44, 1.2, 2.5 um of the mean at 1e10, 1e11, 2.5e11, 5e11 (0.01 to 0.06 s); pyAT 0.9.0 (linear RF) m 46
  fails at 1e11 (mean -3.3 %, rms +3.1 %, node-to-node oscillation +-15 %), m 80 passes (-0.4 %, +0.4 %, 28
  min); BLonD 2.2.4 agrees at 1e10 and 1e11 (0.2, 2.3 um) and diverges above, its krylov method reports
  success on wrong solutions. Ours (damping 0.3) does not converge at 5e11 (converges at 0.1 and 0.03).
  Case A (resistor, semi-analytic): ours 0.2 um and pycolleff 0.01 um pass; pyAT at the limit; BLonD fails
  at c_R 3 (Z(0) forced to 0). Defects found: BLonD Haissinski crashes building the particles; pyAT O(n^4)
  pure-Python Newton step, installed kmax default 1. Changes after the results, flagged in RESULTS.md: pyAT
  axis reversed (fixed by the rule written before: a loss moves the bunch to the head), moments by Simpson
  on own nodes, impedances on exact FFT frequencies, BLonD at 0.05 GHz, extra runs (ours damping 0.1 and
  0.03, pyAT m 80). Recommendation (proposal): keep ours, replace the damped iteration by Anderson
  acceleration (as pycolleff; Alves and de Sa, PRAB 26, 094402 (2023), DOI 10.1103/PhysRevAccelBeams.26.094402
  checked on Crossref), pycolleff as the independent cross-check. Limits: one table, sigma_delta 1e-3.
- User 2026-12-26: ours stays only if it matches pycolleff in accuracy and speed; otherwise pycolleff.
  Solver v2 design (written before code). Changes: (1) wake as a Green function on the grid, built once
  from one xwakes pass with a unit source (same convention as tracking), applied each iteration by FFT
  convolution; checked against a full xwakes pass on a bunch; (2) Anderson acceleration (type II, history
  m, mixing beta, as pycolleff) in place of the damped fixed point; (3) grid fine enough for the kernel.
  Targets, against pycolleff 1.1.0 on the same harness (s3conv/i44/compare): speed, iterations of one
  solution <= 0.1 s on one laptop core at the production grid (kernel build reported separately); case A
  (resistor c_R 1 and 3) mean error <= 0.02 um and pointwise <= 1e-5 (grid stated); case B converges at
  1e10, 1e11, 2.5e11 and 5e11, agreement with pycolleff <= 2.5 um, stationary balance <= 5e-6; Green
  function against a full xwakes pass <= 1e-9 relative. All met: v2 replaces the solver in the code (test
  updated, B44b unchanged since the equilibrium is the same within the targets). One missed: pycolleff
  with a conversion from the wake table to its impedance, validated as in the comparison, and the
  dependency added to the image (rebuild, separate go).
- Solver v2 result (scratch s3conv/i44/compare: ours_v2.py, run_v2.py, v2_metrics.json, kernel_scan.py,
  kernel_pyc.py). Green function against a full xwakes pass 3.4e-11 (first try 1.3e-2: a unit source
  kicks below the float64 resolution of the total energy; fixed with a 1e10 source read on ptau, found
  after the result). Speed, iterations of one solution after compilation: 5, 8, 17, 32 ms at 1e10, 1e11,
  2.5e11, 5e11 (pycolleff 11, 27, 38, 56 ms); Green function 4 to 8 ms; 12 to 91 iterations (pycolleff 17
  to 116). Case B: converges at all four; against pycolleff -0.03, -0.43, -1.21, -2.48 um (mean); balance
  1.5e-6 to 3.4e-6. Case A as designed FAILED (mean -0.10 / -0.23 um, pointwise 3.6e-5 / 1.1e-4, same on a 4x
  finer grid). Cause found after the result: pycolleff's case A ran with a constant R (exact delta), ours
  with the Gaussian kernel of rms sigma_z0 / 50, so the target came from unequal inputs. Checks: the error
  of ours scales as w^2 (sigma / 50, 100, 200, 400: -0.105, -0.025, -0.005, +0.0004 um at c_R 1; pointwise
  down to 1.9e-7); pycolleff on the same kernel gives the same bias (-0.111 / -0.241 um at sigma / 50,
  against -0.105 / -0.226 for ours). On equal inputs ours is within 0.002 um of the reference at sigma /
  400. All targets met with equal inputs: v2 in the code (commit below), `tests/test_haissinski.py` PASS
  with the Green function check (1.4e-10) and convergence at 5e11 (mean 24.86 mm, rms 7.30 mm); 1e11
  solution unchanged (6.466 mm). First call compiles the xtrack kernels (3.7 s, once per process).
- User 2026-12-26: tag the fixes of 42 and 44 now (v23.9.4); go for the late-state comparison; upstream
  suggestion (xtrack or xwakes) on Monday 2026-12-28. Tagged with B42b and B42c still running: the window
  that follows the bunch length (agreed) comes as its own fix and tag after them.
- Late-state comparison L44 (design, written before any run). Question: do the late states of 61000-turn
  runs depend on the start (matched against equilibrium)? Decides whether results started matched carry a
  start bias. Runs (CC, map, 0.2 mm production table, 1e6, seeds 1 to 3, 61000 turns, worktree
  `xsuite_heb.v23-late` at v23.9.4): 1e11, equilibrium, window 10, 2000 slices (3 jobs), against B42b
  (910084 to 910086, matched, same window and slices; code differs by the fix 44 surface, inactive for
  matched, and a removed warning). 2.5e11, window 20 with 4000 slices (slice width as 2000 at window 10),
  equilibrium and matched (6 jobs): at window 10 f_out_window reaches 1e-2 (B44b), so both arms are new.
  Metric: mean over the last 2000 turns of sigma_delta, sigma_z, emit_x, emit_y; d = equilibrium /
  matched - 1, seed noise e as the ladder. Pass (no start bias resolved): |d| <= e in every quantity at
  both N. Reported: max f_out_window (2.5e11 arms valid below 1e-4), d against the earlier references
  821993 to 821998 (window from the turn-0 extremes), the transient over turns 0 to 15000 (exploratory).
  Fail: late states started matched at that N carry a start bias; affected runs listed from the summaries
  (tag 44). Power: e at 2.5e11 was 7.8 % on sigma_delta (T3), so a smaller bias is not resolved there.
  Cost: 9 jobs, 4 x 8, 64G, 20 h (11 to 13 h and 31 GB measured at 2000 and 4000 slices: 910084, 907259).
  Submitted (v23.9.4, 24ac2dd): 1e11 equilibrium CC 917374 to 917376; 2.5e11 equilibrium 917377 to 917379,
  matched 917380 to 917382 (seeds 1 to 3 each).
  L44 result (2026-12-27; all 9 COMPLETED, 12.1 to 13.5 h; `v23_analysis/s3conv/l44`: l44.py, l44.log,
  s3_l44_20261227.png). d (e), equilibrium against matched, last 2000 turns. 1e11: sigma_delta +0.08 %
  (0.10 %), sigma_z +0.05 % (0.10 %), emit_y -2.0 % (10.2 %), emit_x +27.9 % (15.1 %): BEYOND. 2.5e11:
  sigma_delta +2.1 % (11.5 %), sigma_z +1.6 % (9.9 %), emit_x -0.8 % (10.3 %), emit_y -0.1 % (2.0 %).
  FAIL as written, on emit_x at 1e11 alone; no start bias resolved in sigma_delta and sigma_z at both N
  (power at 2.5e11: a bias below 11 % is not resolved). Against 821993 to 821998 every d is within e (emit_x
  at 1e11 +37 % with e 51 %). f_out_window: 0 at every turn for the equilibrium start at 1e11 (matched: up
  to 8.8e-5 until turn 8192), which supports the reading of B42b (the matched start swings out); 0 in both
  2.5e11 arms at +-20 sigma_z. Transient (exploratory): at 2.5e11 the matched start overshoots to 3.0e-3
  and needs about 15000 turns to join the equilibrium start (2.3 to 2.5e-3).
  emit_x at 1e11 (reading, a proposal): the series is a sawtooth, 32 to 138 nm within single runs, with
  steps every few thousand turns; a 2000-turn mean samples one phase of it and the 3-seed e is not stable
  (15 % here, 51 % for the same matched start in 821993 to 821995). Outside the designed metric, turns
  30000 to 61000: equilibrium 74.7 nm (seeds 73.4, 85.9, 64.8), matched 72.7 (76.6, 73.8, 67.6), turn-0
  window 58.9 (44.0, 70.5, 62.3). A start bias in emit_x at 1e11 is neither shown nor excluded by this
  metric. Open: the sawtooth itself (emit_x from 0.51 nm at turn 0 to about 100 nm) is a transverse
  result at 1e11 on the 0.2 mm table and has no entry of its own.
- B42b and B42c results (scratch s3conv/b42bc: b42.py, b42.log, s3_b42bc_20261226.png). B42b (910084 to
  910086 against 821993 to 821995), last 2000 turns, d (e): sigma_delta -0.12 % (0.24 %), sigma_z -0.09 %
  (0.21 %), emit_x +7.1 % (51 %), emit_y -0.9 % (12 %): equivalent. f_out_window not 0: up to 4.4e-5,
  8.8e-5, 8.2e-5 (44 to 88 of 1e6 particles) on turns 943 to 8192, once per synchrotron period, 0 after
  turn 8192 and in the metric window. FAIL of the f_out_window criterion as written; the late state passes.
  Reading, a proposal: the head of the matched-start bunch swings past +-39.4 mm during the transient (44,
  mean_z near 3 mm, sigma_z 6.4 mm at the maximum). Test: the L44 1e11 runs start from the equilibrium with
  the same window and record f_out_window. B42c (910087 to 910089, +-20 sigma_z, 16000 slices, against
  903534 to 903536): max f_out_window 1e-6 to 2e-6, PASS (limit 1e-4). d (e): sigma_delta -0.46 % (0.25
  %), sigma_z -0.44 % (0.24 %), emit_x +0.8 % (17 %), emit_y -1.4 % (1.9 %): the turn-0 window (1.5 to
  1.8 % outside) biases the late 0.1 mm 2.5e11 state by -0.45 %, resolved; as written the old cell stays
  set aside (B42c replaces it). The approach to the equilibrium is slower with the wide window (sigma_z
  at turn 5000 lower). Elapsed 12.4 to 13.8 h against 8.9 to 9.0 h; B42b took 12.4 to 13.0 h against 6.9
  to 9.1 h at equal slices, so node type dominates and the cost of 16000 slices is not resolved.
- User 2026-12-26: window for 42, option A now, then option C (slice width as the input, a separate step,
  with the slicing rule); option B (window following the bunch) kept as the fallback if C does not work out.
  Fix 42 A (design, before code). Default window +-20 matched sigma_z (was 10) and default slice count
  1000 (was 500), so the default slice width is unchanged; `submit_tmci.sh`, `submit_ramp.sh`,
  `run_simulation.py` and the class default; `submit_microwave.sh` default 4000 (was 2000, same width).
  Runs that pass WAKE_SLICES keep their count, so their slice width doubles unless they double it: the
  setup log prints the slice width in um and in sigma_z. Basis: B42c (+-20 sigma_z, at most 2e-6 outside
  at 2.5e11 on the 0.1 mm table, sigma_z 15.4 mm) and B44b (+-10 sigma_z: up to 1e-2 outside at 2.5e11).
  Cost: twice the slices per run at equal width (run time not resolved by B42c, node type dominates).
  Benchmark B42d (CC, smoke, 300 turns): T0.2, 2.5e11, 1e6, seed 1, neither WAKE_WINDOW nor WAKE_SLICES
  set. Pass: log shows +-78.86 mm, 1000 slices, slice width 157.7 um (0.04 sigma_z), f_out_window written.
  Physics at this window: B42c, and the 2.5e11 arms of L44 (+-20 sigma_z, 4000 slices).
- Fix A committed (e6da99b). B42d PASS (CC 918709, worktree v23-winA, 20 min): log "1000 slices over
  [-78.86, 78.86] mm, width 157.7 um = 0.04 sigma_z"; inputs wake_window 20, n_slices_wake 1000;
  f_out_window 300 turns, max 0 (B42a at +-10 sigma_z, 0.1 mm table: 5.3 % outside by turn 291). Tag
  after approval. Approved by Adnan Ghribi 2026-12-27 ("Ok, do"): tag v23.9.5.
- T2 result (2026-12-27; CC 908439, 908440, 908442, 24 to 26 h; `v23_analysis/s3conv/t2`: t2.py, t2.log,
  s3_t2_20261227.png). 1e11, 0.1 mm table, 8000 slices, last 2000 turns, sigma_delta [1e-3] (seed sd):
  2.5e5 3.366 (0.003), 1e6 2.131 (0.002), 4e6 1.561 (0.005); sigma_z 13.25, 8.43, 6.41 mm. 0.2 mm at 1e6:
  1.519, 6.26 mm. FAIL as written on both criteria: 4e6 differs from 1e6 by -27 % (T2 pass: within e), and
  from the 1.685e-3 prediction by -7.4 % (2 sem 0.35 %; bound 3 %). The result lies outside both written
  readings (below the prediction, not near 2.1e-3). The line sigma_delta^2 = a + b / N fails: three-point
  residuals 10 to 30 sem; the slope in 1/N is 2.26e6 from 2.5e5 to 1e6 and 2.80e6 from 1e6 to 4e6. At 4e6 the
  0.1 mm cell sits 2.8 % above the 0.2 mm cell at 1e6 (+40 % at 1e6): shot noise carries most of the 1e11 gap
  at 1e6.
Explanation of the T2 curvature, design (2026-12-27, written before the computation; user: "Ok, do").
- Question: why does the heating fall faster than 1/N from 1e6 to 4e6 than from 2.5e5 to 1e6?
- Derivation. N_mp macroparticles of charge e N_b / N_mp; slice counts n_k Poisson with mean N_mp lambda_k dz.
  The kick at z, K(z) = (e N_b / N_mp) sum_k n_k W(z - z_k) / E, has a random part of variance
  (e N_b / E)^2 / N_mp sum_k lambda_k dz W(z - z_k)^2. Over the bunch: D = <Var K> = (e N_b / E)^2 / N_mp
  * integral integral lambda(z) lambda(z') W^2(z - z') dz dz'. When W^2 is short against sigma_z, D = A / N_mp
  * integral W^2 * integral lambda^2, and integral lambda^2 = 1 / (2 sqrt(pi) sigma_z) for a Gaussian:
  D is proportional to 1 / (N_mp sigma_z). The heating lengthens the bunch, which lowers D: negative
  feedback. sigma_delta^2 = s_inf^2 + kappa tau D(N, lambda_N) / 4, with lambda_N the equilibrium profile
  at N and kappa a constant (H found 0.57 on a fixed bunch). At 2.5e5 sigma_z is 2.07 times the 4e6 value, so
  the fixed-bunch line through 2.5e5 and 1e6 underestimates the slope at large N: the sign seen in T2.
- Computation (no tracking): D per run, with the method of h_calc.py (xwakes, the run slicing: 8000 slices
  over the window of the job log), on the measured profile of each run (phase_space/zeta, last 20
  snapshots, 1e5 particles; no Gaussian assumption), N_mp of the run, 4 draws. tau 15245 turns.
- Checks. (1) D * N_mp * sigma_z equal within 10 % across the three N (derived scaling; profile shape
  changes allowed by the double integral). (2) kappa from the pair 2.5e5 / 1e6 equals kappa from 1e6 / 4e6
  within 2 sigma (seed sem of sigma_delta^2, draw spread of D). Pass: the bunch-length feedback of white
  shot noise explains the curvature, and s_inf^2 = sigma_delta^2 - kappa tau D / 4 gives the N-converged
  0.1 mm value, compared with the 0.2 mm cell. Fail of (2): another N dependence is needed (coherent response
  of the bunch to the noise), and no N-converged value is quoted.
- Change of input before the result (surprise): phase_space/zeta holds the first 200 turns (sigma_z 4 to 6
  mm), not the equilibrium. Profiles taken instead from all particles of the last checkpoint
  (`_run_state/*/checkpoint.npz`, turns 31300 to 60800, stationary part; sigma_z equal to the run output
  within 0.1 %); 907253 has no checkpoint, so 2.5e5 uses seeds 2 and 3.
- Result (t2_feedback.py, t2_feedback.log, t2_feedback_fig.py, s3_t2_feedback_20261227.png). D per turn
  (delta^2): 2.5e5 3.19e-9 (sem 3.4 %), 1e6 1.18e-9 (3.3 %), 4e6 4.08e-10 (5.7 %). Check 1 PASS: D N_mp
  sigma_z constant within 6.2 % (D N_mp rises by 2.05 from 2.5e5 to 4e6, sigma_z falls by 2.06). Check 2
  FAIL as written: kappa 0.888 +- 0.051 (2.5e5 / 1e6) against 0.718 +- 0.043 (1e6 / 4e6), 2.6 sigma; no
  N-converged value quoted (s_inf from the three N: 1.33, 1.00, 1.10e-3).
- Reading. The bunch-length feedback is the cause of the curvature in sign: the noise per particle scales as
  1 / (N_mp sigma_z), and the fixed-bunch line of the prediction ignores it. In size it over-corrects: with
  kappa constant it predicts a slope ratio 1.53 between the two pairs, T2 measures 1.24. A second N-dependent
  term, about 20 % in the response kappa, is present; larger heating per unit D for the longer bunch.
  Candidates, not tested: amplitude-dependent synchrotron frequency (the 2.5e5 bunch fills 13 mm of the
  bucket), turn-to-turn correlation of the noise (a particle stays near the same slices), the coherent wake
  response of the heated bunch. With kappa 0.72 to 0.89 the noise still carries 46 to 57 % of sigma_delta^2
  at 4e6: the 0.1 mm cell is not converged in N at 4e6, and its 2.8 % distance to the 0.2 mm cell at 1e6
  (itself about 17 % noise, H) is no bound on RW physics below 0.2 mm.
Fix 42 C, slice width as the input (design 2026-12-27, before code; user: "Ok go"; approval needed).
- Problem: the run takes a slice count, so the slice width follows the window (A doubled the window and the
  default count to keep the width). The error of the wake kick depends on the width against the smoothing of
  the table, m = sigma_w / dz (M2, derived: 1.3e-2, 3.3e-3 at m 2.5, 5, k sigma_w = 1, the same at 0.4, 0.2,
  0.1 mm on fine-grid tables; scales as m^-2), and the shot noise does not depend on dz once W is resolved
  (M4). The width is the physics input; the count is derived.
- Code. `--wake_dz` [m] replaces `--wake_slices` (run_simulation.py, config key `wake_dz`, WAKE_DZ in
  submit_tmci.sh, submit_ramp.sh, submit_microwave.sh); the count is ceil(2 wake_window sigma_z / dz), the
  window then widened to count * dz (centred), so dz is exact. HDF5 inputs keep `n_slices_wake` (derived) and
  add `wake_dz`. Default dz: sigma_w,min / m, sigma_w,min the smallest smoothing in the table (RW term for the
  rw0.2 / rw0.1 tables, 0.4 mm otherwise), from a table metadata key `smoothing_min_m` written by
  rf_scaling.py, and for the existing tables from a sha256 map, as `wake_table.beta_avg`. A table without it
  is refused unless WAKE_DZ is given. The damper keeps the wake slicing. No old `wake_slices` path: runs in
  flight keep their frozen clones.
- Rule value m: not chosen here. It comes from T1 (revised 2026-12-25, fine-grid tables, 18 jobs, approved,
  held): the smallest m whose step to 2 m is within e at both sigma_w (criterion (a)). T1 compares slice counts
  at equal N_mp, so the shot noise, independent of dz (M4), cancels to first order; the bunch-length feedback
  of T2 (D proportional to 1 / sigma_z) enters only through the sigma_z change, second order. Until T1, the
  default m is 5.3, the width of the 0.2 mm production runs (2000 slices over +-9.62 sigma_z0), labelled
  unverified: it decides no physics result, and every study run passes WAKE_DZ.
- Benchmarks. B42e (smoke, CC, 300 turns): T0.2, 1e11, seed 1, window 20; v23.9.5 with 4000 slices against
  C with WAKE_DZ = 2 * 20 * 3.943 mm / 4000 = 39.43 um (count computed with a rounding guard, so a width that
  divides the window exactly gives that count); pass: the logged count and cuts equal, all bunch series
  bit-identical over 300 turns. B42f (local): the default dz of each production table from its metadata or
  sha256 (0.4 mm tables 75.5 um, rw0.2 37.7 um, rw0.1 18.9 um at m 5.3), and refusal of an unknown table.
- Cost: no CPU before T1 beyond B42e (2 jobs, 20 min). T1: 18 jobs, about 36 h at 8000 slices; the window
  of +-20 sigma_z doubles the counts of the 2026-12-25 design at equal width (16000 at 0.1 mm m 10.5).
- If T1 (b) fails (no rule in m alone), C keeps the input and the default stays labelled; the user named B
  (window following the bunch) as the fallback.
- User 2026-12-27: design approved with no default ("Approved for both"): WAKE_DZ is required with the wake
  or the damper until T1 gives m; the table smoothing lookup (metadata key, sha256 map) and B42f come with
  the default, after T1. T1 released.
- Fix C committed (c02c8b6): run_simulation.py refuses a run with wake or damper and no --wake_dz before the
  setup; count ceil(2 wake_window sigma_z / dz - 1e-9) (2 * 20 * 3.943 mm / 39.43 um = 4000.0000000000005);
  cuts +-count * dz / 2; without wake and damper the cuts are infinite (f_out_window 0). Scripts that always
  run wake or damper (diag, mpicmp, test, the step 5 and 6 benchmarks, rf campaign) require WAKE_DZ at
  submit time; submit_microwave.sh passes the study 2 widths (sigma_z / 100, and 20 sigma_z / N for the
  convergence counts over the about +-10 sigma_z window of those runs); submit_ramp_window_bench.sh 157.7 um.
  Local smoke (2000 particles, 3 turns): log "4000 slices over [-78.86, 78.86] mm, width 39.43 um", inputs
  wake_dz 3.943e-5, n_slices_wake 4000; no-wake run completes; refusal message without the width.
- T1 at C (written before submission): fine-grid tables, 1e11, 1e6, seeds 1 to 3, window 20 (default),
  BUNCH matched as the second arm. Widths of the 2026-12-25 counts over the +-9.62 sigma_z0 window of the
  production runs, dz = 2 * 9.62 * 3.943 mm / N: 75.86, 37.93, 18.97, 9.48 um (N 1000 to 8000), m 2.64,
  5.27, 10.5, 21.1 at 0.2 mm; 18.97, 9.48 um (m 5.27, 10.5) at 0.1 mm. 18 jobs, 64 GB, 24 h (B42c, 16000
  slices: 12.4 to 13.8 h). Submitted after B42e passes. Criteria as written 2026-12-25. Against the
  production arm the window differs (+-20 sigma_z against the turn-0 extremes): equal at 1e11 within e (B42b).
- B42e FAIL as written (CC 922894, v23-winA e6da99b, 4000 slices, against 922895, v23-winC f224327, WAKE_DZ
  39.43 um; 19 min 45 s and 19 min 51 s; scratch s3conv/b42e: b42e.py, b42e.log). Logged count and cuts
  equal to two decimals (4000, +-78.86 mm); 2 of 16 bunch series bit-identical. Phase-space snapshots (5000
  particles) equal to turn 31, then single particles differ by 1e-15 to 1e-12 on some turns; the bunch
  moments differ from turn 181 (sigma_z, sigma_delta at most 1.8e-3 relative over 300 turns).
- Surprise, documented before any further run: the inputs differ in the last bit. Old cut 20 * sigma_z =
  0.07886000000000001 m and dz 3.943000000000001e-05 m; new count * dz / 2 = 0.07886 m with dz 3.943e-05 m.
  Rivals: (u) the one-ulp difference of cuts and slice width, amplified by the turbulent bunch; (r) the run
  does not reproduce itself bit for bit on CC (nodes 0045 and 0046, both htc). Discriminating runs, same
  settings, 2 jobs: (i) C with WAKE_DZ = 3.943000000000001e-05 (count 4000, cuts 0.07886000000000001 m, the
  old floats); (ii) the v23.9.5 arm again. (i) and (ii) bit-identical to 922894: (u). (ii) differs from
  922894: (r), and B42e cannot be judged bit for bit; the criterion then becomes equal within the seed
  noise of the 300-turn moments, a new analysis to be approved. T1 waits for this.
- Discriminating runs (b42e_diag.log): (i) 923445 (C, WAKE_DZ 3.943000000000001e-05, node 0053) and (ii)
  923446 (v23.9.5 again, node 0054) are both bit-identical to 922894 in all 16 bunch series and the
  phase-space snapshots. Rival (r) ruled out (the run reproduces itself across nodes); (u) holds: fix C is
  equivalent to v23.9.5 at equal floats. B42e PASS on the reading written before (i) and (ii). A one-ulp
  change of the slice width moves sigma_z and sigma_delta by up to 1.8e-3 in 300 turns at 1e11: the
  turbulent bunch amplifies round-off; seed-to-seed spread is the resolution of every comparison.
- T1 submitted 2026-12-27 from v23-winC (f224327), as written above: CC 923753 to 923770 (0.2 mm: 75.86,
  37.93, 18.97, 9.48 um; 0.1 mm: 18.97, 9.48 um; seeds 1 to 3 each), 64 GB, 24 h.
- T1 result (2026-12-27; 18 of 18 COMPLETED, 12.2 to 12.7 h; f_out_window 0 in every run; scratch
  s3conv/t1: t1.py, t1.log, s3_t1_20261227.png). sigma_delta [1e-3], mean of 3 seeds: 0.2 mm 1.5140 (m
  2.64), 1.5181 (5.27), 1.5179 (10.5), 1.5198 (21.1); 0.1 mm 2.1540 (5.27), 2.1548 (10.5). d (e) of
  sigma_delta between successive m: 0.2 mm +0.274 % (0.266 %), -0.014 % (0.308 %), +0.127 % (0.283 %); 0.1
  mm +0.038 % (0.083 %). sigma_z: +0.235 % (0.244 %), -0.022 % (0.291 %), +0.121 % (0.245 %); +0.036 %
  (0.075 %).
  (a) FAIL as written, on the clause "falls with m" alone: |d| is 0.274, 0.014, 0.127 %. Explained: the
  last two are both below e (0.28 to 0.31 %), so their order is not resolved; the clause cannot be tested
  below the seed noise and should have read "falls with m until it is within e". The other clause passes:
  m 5.27 to 10.5 within e at both sigma_w, in sigma_delta and sigma_z.
  (b) PASS: at m 5.27 to 10.5 the 0.2 and 0.1 mm d differ by -0.052 % (sigma_delta) and -0.058 %
  (sigma_z), inside either e.
  Rule value by the sentence written above (smallest m whose step to 2 m is within e at both sigma_w):
  m 5.27. At 0.2 mm the step from m 2.64 is beyond e in sigma_delta (+0.274 % against 0.266 %) and within
  in sigma_z; 0.1 mm has no m 2.64 arm. The late state is converged in the slice width to 0.3 % at 0.2 mm
  and 0.08 % at 0.1 mm from m 5.27. The default (dz = sigma_w / 5.27 from the table smoothing, B42f) is
  the separate step, on the user's approval.
  KNOWN_ISSUES 41 benchmark, fine-grid / production - 1, d (e) of sigma_delta: 0.2 mm m 5.27 -0.066 %
  (0.331 %), m 10.5 -0.226 % (0.204 %); 0.1 mm m 10.5 +1.143 % (0.125 %); sigma_z -0.055 %, -0.204 %,
  +1.066 %. The 0.030 mm grid lowers the 0.1 mm late state by 1.1 %, resolved (9 times e); at 0.2 mm the
  effect is at the noise. Confound: the production arm has the turn-0 window, T1 +-20 sigma_z; at 0.2 mm
  1e11 the window alone gave -0.12 % (B42b, e 0.24 %), at 0.1 mm 1e11 it was not measured. The fix
  (default grid rw) and its tag on the user's approval.
- N0.2 partial (2026-12-27; 2.5e5 runs 909879 to 909881 and 909885 to 909887 against the 1e6 runs; 4e6
  running; `v23_analysis/s3conv/n02`: n02_partial.py, n02_partial.log). Metric and line as written
  2026-12-26. 0.2 mm: sigma_delta 1.567e-3 (2.5e5), 1.519e-3 (1e6), +3.12 % (e 0.30 %); a 2.259e-6,
  b / 1e6 2.2 % of a (below 3 %, two points; line at 4e6: 1.507e-3). 0.4 mm: 0.814e-3, 0.722e-3, +12.8 %
  (e 2.9 %); b / 1e6 9.9 % of a: FAIL as written. Gap 0.2 over 0.4 mm in sigma_delta^2: 4.43 at 1e6,
  4.77 +- 0.18 in a. Outcome as written ("physical when both tables pass") not reached. Reading, a
  proposal: the gap does not close with N, so the 0.4 to 0.2 mm blow-up is wake-driven, not macroparticle
  noise; with the slice check (4000 equal 2000) it is the response to the RW wake of the 0.2 mm table. Its
  physical size stays open: the equilibrium is not converged in the smoothing. Open: at 0.4 mm the 1e6
  runs oscillate (0.70 to 0.80e-3) and the 2.5e5 runs do not (regimes may differ, line doubtful); the
  measured noise term at 0.2 mm (4.9e-8) is 8 times below the H upper estimate (3.9e-7); the 0.1 mm noise
  share from the feedback test (46 to 57 % at 4e6) would put its N-infinite sigma_delta (1.0 to 1.15e-3)
  below the 0.2 mm a (1.50e-3), which does not fit. emit_x, emit_y: 2.5e5 against 1e6 within e at both
  tables (e 12 to 58 %, weak test).
- Fix C approved by the user 2026-12-27, tagged v23.9.6. The default slice width (from the table
  smoothing and the T1 value of m, benchmark B42f) is a later step, designed and approved on its own.

Mechanism of the smoothing dependence, claims audit, study 3 (2026-12-27, written before any computation;
user request 2026-12-27: no unsupported or unverified claim left in the explanation given in chat).
- Question (Adnan Ghribi): the bunch spectrum ends near 12 GHz; how can 100 to 500 GHz decide the
  equilibrium? The explanation given (microwave instability on |Z/n|, flat with NEG, growth rising with
  frequency) was a reading of the exploratory zspec entry, not a tested statement. Errors already found
  in it: |Z/n| of the tracked RW term is not flat near 3 mOhm, it falls from about 10 mOhm at 3 GHz to
  about 3 mOhm near 300 GHz and peaks near 9 mOhm at 0.9 THz (zspec panel B); the line-density spectra
  proposed as a new test exist (zspec panel C, 5000 particles, turns 100 to 199) and are inconclusive
  (bumps at the shot-noise floor); a Keil-Schnell circle on |Z/n| would give T0.4 and T0.2 the same
  threshold wherever both pass the same |Z/n|, so it does not by itself explain the smoothing dependence.
- Claims and status before the tests. C1 the smooth bunch does not see the table change (energy loss,
  potential well): unverified. C2 the instability is a coasting-beam microwave instability of ripples
  shorter than the bunch: unverified (M3 scaling test failed). C3 the unstable band is the band the finer
  table adds: unverified. C4 the NEG term, not bare Cu, carries it: supported by the wall matrix (measured),
  mechanism unverified. C5 which of Re Z and Im Z drives: unknown. C6 growth rises with frequency:
  unverified. C7 the wall model holds near 1 THz (DC conductivities, relaxation time 0): assumption.
  C8 transverse sees no table or N effect because the dipole noise is second order: reasoned, weak
  measured test (N0.2 partial). Sourced, not in question: cold-beam sigma_delta 1.6e-4 (parameter file),
  RF, BPM and bellows cut at 0.4 mm (upstream CST), two-layer model against IW2D (0.4 %).
- A1, dispersion relation (analysis, local). Linearised Vlasov for a coasting beam with Gaussian energy
  spread, derived in the script header: for a ripple exp(i(k z - Omega t)), d zeta / dt = -eta c delta,
  1 = lambda_0 G(k) / (i E T0) * integral g'(delta) / (Omega + k eta c delta) d delta, with lambda_0 the
  peak line density of the bunch (Boussard), G(k) the Fourier transform of the energy change per source
  particle against lag, taken from one pass of the xwakes element (`haissinski.green`, the tracking
  convention, full table: RW, RF, BPM, bellows). Landau continuation by the Faddeeva function. Output per
  table and bunch state: the threshold population N_th(f) (ray from the origin through G(k) against the
  stability boundary; no crossing: stable at any N), and the growth rate at 1e11. Checks of the script
  before use: (i) a pure resistance reproduces the Keil-Schnell value 2 pi |eta| E sigma_delta^2 / I_pk
  within a factor 0.6 to 1.7 (the circle is an approximation of the Gaussian boundary); (ii) Re and Im
  sign: a positive resistance gives energy loss, a pure inductance (bunch lengthening sign above
  transition, as the Haissinski solution with this table shows) gives no growth at any N.
  States: S0 start (sigma_z 3.943 mm, sigma_delta 1.0e-3), E4 (T0.4 equilibrium 4.297 mm, 0.722e-3),
  E2 (T0.2: 6.263 mm, 1.519e-3), all 1e11. Tables T0.4, T0.2, T0.1, and the cu, neg50nm, neg300nm
  variants at 0.2 mm. Validity band of the coasting picture: wavelength below sigma_z (f above c / sigma_z)
  and growth time below a synchrotron period (1 / Qs = 30 turns), reported per mode.
  Criteria, fixed now. (a) Marginal state: min over the valid band of N_th is within a factor 1.5 of 1e11
  for T0.4 at E4 and for T0.2 at E2. (b) The finer table destabilises the coarser equilibrium: T0.2 at E4
  has N_th below 1e11 / 1.5, with its most unstable frequency above the T0.4 cut (148 GHz). (c) Wall order
  at 0.2 mm at E2: N_th(neg300) < N_th(neg150) < N_th(neg50) < N_th(cu). All three hold: C2, C3, C6
  supported by calculation, and C5 read from N_th with Re only and Im only. (a) or (b) fails: the
  coasting-beam microwave reading is withdrawn; rivals to test next: (r1) bunched-beam instability of a
  mostly inductive wake (mode coupling through the potential well; needs a Vlasov or mode solver),
  (r2) a numerical effect not seen by the N and slice checks (table grid, window). The measured equilibria
  are known before this calculation: it has no free parameter (peak current, Gaussian spread, full table).
- A2, smooth-bunch quantities (C1): Haissinski solution (`haissinski.solve`, the run solver) at 1e11 with
  T0.4, T0.2, T0.1: sigma_z, centroid, wake loss. Pass for C1: sigma_z and loss differ by less than 1 %
  between tables.
- A3, wall model near 1 THz (C7): relaxation times and mean free paths from a checked source; omega tau and
  mean free path over skin depth at 0.1, 0.5 and 0.9 THz for Cu and NEG. Reported; if either exceeds 0.3
  in the band, an IW2D rerun with relaxation times is designed.
- T, tracking (designed after A1, to approve): full-particle line-density spectra during the onset
  (short runs ending at chosen turns, the end checkpoint holds every particle), against the A1 unstable
  band and growth rate.
- A1 result (2026-12-27; `v23_analysis/s3conv/mech`: a1_dispersion.py, a1_dispersion.log). Checks pass
  (resistance 1.434 times Keil-Schnell, capacitance 1.000, inductance stable at any N). Min N_th / 1e11 for
  wavelength below sigma_z: T0.4 at E4 1.63, T0.2 at E4 1.43, T0.2 at E2 4.48, T0.1 at E2 4.45; S0: 3.07,
  2.63, 2.34. (a) FAIL (1.63 outside 1.5; 4.48). (b) FAIL: T0.2 at E4 is not below 1e11 / 1.5, its lowest
  threshold is at the validity edge (70 GHz), 2.1e11 at 150 GHz, 4.2e11 at 300 GHz. (c) FAIL: cu 3.82,
  neg50 4.12, neg150 4.48, neg300 4.46, the reverse of the measured blow-up. C5: Re only within 20 % of the
  full thresholds, Im only above 5e11 everywhere: the inductive part does not destabilise in this theory.
  Predicted ladder step: N_th proportional to sigma_delta^3, +4.5 % in sigma_delta; measured +110 %.
  As written: the coasting-beam microwave reading (C2, C3, C6) is withdrawn. Tracked full-table impedance
  (T0.2): Re Z/n 1.72, 0.96, 0.48 mOhm and inductive 1.71, 2.40, 1.29 mOhm at 50, 150, 300 GHz. Not as
  designed: the growth-rate output was dropped (root search unreliable, and no mode above threshold in the
  valid band); G(k) changes by up to 41 % at 50 GHz and 16 % above 55 GHz between lag spans of 160 and
  200 mm (narrow-band content), small against the margins of the verdict.
- A2 result (a2_haissinski.log): 1e11, sigma_z 4.850, 4.854, 4.859 mm, centroid 6.505, 6.508, 6.548 mm, wake
  loss 6.960, 6.962, 7.005 MeV for T0.4, T0.2, T0.1. T0.2 against T0.4: +0.08 %, +2.8 um, +0.04 %. C1 PASS.
- A3 not done. T not designed: its reference (the A1 unstable band) does not exist.
- State: the step from 0.4 to 0.2 mm is not macroparticle noise (N0.2 partial), not slicing (slice check),
  not the static potential well (A2), and not a coasting-beam microwave instability (A1). Rivals, untested:
  (r1) bunched-beam instability of the mostly inductive wake; (r2) a defect of the wake model or of its use
  above 150 GHz. The blow-up is not established as machine physics.
- Literature, 2026-12-27 (user: check the literature regularly). Read in the sources:
  (L1) K. L. F. Bane, Y. Cai, G. Stupakov, Threshold studies of the microwave instability in electron
  storage rings, SLAC-PUB-14191 (2010), Phys. Rev. ST Accel. Beams 13, 104402,
  doi:10.1103/PhysRevSTAB.13.104402 (pages 1 to 3 read). The strong instability follows the Boussard
  criterion; a resistive impedance, with an asymmetric bunch and negligible tune spread, can drive a weak
  instability (K. Oide, their refs. 5 and 6), whose threshold depends on the damping time, for a pure
  resistance as tau_d^-1/2. Their damping parameter beta = 1 / (omega_s tau_d) is 1.25e-3; ours is
  1 / (2 pi 0.0338 * 15245) = 3.1e-4. Our bunch is strongly asymmetric (A2: centroid +6.5 mm, wake loss
  7.0 MeV per turn at 1e11 against U0 1.3 MeV). A1 (coasting beam, no damping, no bunch shape) cannot
  see a weak instability: rival (r1) has a named candidate. Not shown: that it depends on the smoothing.
  (L2) W. Li, T. He, Z. Bai, Terahertz scale microbunching instability driven by nonevaporable getter
  coating resistive-wall impedance, arXiv:2309.12779, doi:10.1103/PhysRevAccelBeams.27.034401 (arXiv HTML
  read to Sec. IV.4). NEG coating gives a resonator-like impedance peak in the terahertz range and a
  microbunching instability with sawtooth energy spread; tracking with a pseudo-Green function is very
  sensitive to its length and to noise: 0.1 mm hides the instability that 0.01 to 0.02 mm shows, and
  convergence in macroparticles is not reached at 5e7 for 0.01 mm. Their ring: 2.2 GeV, sigma_z 2.1 mm,
  NEG 0.5 to 1 um, 1e-6 to 1e-5 Ohm m. Same direction as our ladder (finer smoothing, more blow-up);
  our 0.2 mm table does not reach our 0.9 THz peak (window 8e-4 there), so L2 does not explain the 0.4 to
  0.2 mm step by itself. They state the NEG conductivity at high frequency is uncertain (C7).
  (Verified 2026-12-31, see the entry of that date.) K. Oide, weak instability with a purely resistive wake, about 1995 (KEK; cited by L1 as
  ref. 5, not read). E. Belli et al., Phys. Rev. Accel. Beams 21, 111002 (2018), NEG
  thickness and FCC-ee single-bunch thresholds (search abstract only, authorship not confirmed).
  Consequence for the next test: the second instrument should be a bunched-beam solver with radiation
  damping and no macroparticles (Vlasov-Fokker-Planck, Warnock and Ellison, as L1), with the damping
  parameter varied to separate a weak from a strong instability.
- VFP, bunched-beam Vlasov-Fokker-Planck solver, design (2026-12-27, approved by the user the same day;
  written before any code or run).
  Question: does the longitudinal Vlasov-Fokker-Planck equation, with the tracked wake tables and no
  macroparticles, give the 0.4 to 0.2 mm step in sigma_delta at 1e11 (tracking: 0.722e-3 and 1.519e-3,
  ratio 2.10)? If it does: is the instability weak (set by the damping time, L1) or strong, and in which
  frequency band does it grow?
  Derived before the design (to be shown in a figure with the results): the tracking applies the wake of
  the whole ring in one kick per turn (one `wake_field` element), and the slippage per turn is
  alpha C delta = 9.2375e-6 * 90.65 km * delta = 0.84 mm at delta 1e-3 (check: over 2 pi Qs it gives
  sigma_z 3.94 mm, the table value). A ripple of wavelength l is phase mixed in one turn by
  2 pi * 0.84 mm * (sigma_delta / 1e-3) / l rad rms: 2.6 rad at 150 GHz, 5.3 rad at 300 GHz for 1e-3.
  The one-kick map is close to the distributed ring only where this is small against 1: below about
  57 GHz at 1e-3 (79 GHz at 0.72e-3, 37 GHz at 1.5e-3). The band that the 0.2 mm table adds (150 to
  300 GHz) is outside. The resistive wall is distributed in the machine. New rival (r3): the step is a
  property of the one-kick-per-turn map, not of the distributed ring. Not tested by A1 (continuous time)
  nor by the N and slice checks.
  Instrument: phase-space density f(z, delta) on a grid, operator splitting per step (Warnock and
  Ellison, SLAC-PUB-8404): energy kick from RF, U0 and wake (shift along delta per z column), radiation
  damping and quantum diffusion in delta, slippage (shift along z per delta row). The wake kick is the
  convolution of the line density with `haissinski.green` (tracking convention, full table). n_s steps
  per turn, each with 1 / n_s of the kick, damping and slippage: n_s = 1 is the tracking map (form M),
  n_s large the distributed ring (form C). Own script (analysis, `v23_analysis/s3conv/mech/vfp.py`),
  because one instrument must do both forms; Inovesa (KIT, GPL-3, v1.1.2, reads an impedance file) is
  continuous only and is kept as an independent check of form C, on the user's go for the download.
  Parameters: those of the runs (20 GeV, V 64.2506 MV, 800 MHz, U0 1.3119 MeV, alpha 9.2375e-6, damping
  15245 turns, natural sigma_delta 1.6e-4), start as the tracking (Gaussian 3.943 mm, 1.0e-3), 61000 turns,
  metric as the tracking (mean of the last 2000 turns of sigma_delta and sigma_z). Grid: z step at most a
  quarter of the table smoothing length, delta step at most a quarter of the natural sigma_delta, box
  holding the density to 1e-8 of its peak (reported).
  V0, checks before use. (i) No wake: sigma_delta relaxes to 1.6e-4 and sigma_z to 0.65 mm within 1 %,
  with the e-folding of the damping time within 2 % (bounds the numerical diffusion). (ii) Static:
  at the highest population that stays stationary, profile against `haissinski.solve`: sigma_z and centroid
  within 1 %. (iii) Published case: one threshold of L1, read in the paper and recorded here before the
  run, within the scatter L1 states. (iv) Grid: the T0.2 run of V1 with both grid steps halved, sigma_delta
  within 5 %. A failed check stops the study.
  V1, form M (n_s 1), T0.4 and T0.2 at 1e11. Pass (the equation reproduces the tracking): sigma_delta
  within 10 % of 0.722e-3 and of 1.519e-3. Ratio below 1.2: the step needs macroparticles or slices and
  the tracking is in question. Between: reported as partial, no verdict.
  V2, form C, same two tables: n_s 4 and 16, and 64 if 4 and 16 differ by more than 5 %. Ratio
  sigma_delta(T0.2) / sigma_delta(T0.4) above 1.5 at the converged n_s: the step holds for the distributed
  ring (r3 rejected). Below 1.2: r3 supported, the step is a property of the one-kick map; consequence to
  design then: a KNOWN_ISSUES entry and a validity limit of the one-kick wake in frequency. Between:
  partial.
  Stop and report after V2. V3 only on the user's go.
  V3, weak or strong, in the form that V2 retains: threshold in population (first of 1, 2, 3, 5, 7, 10 e10
  where sigma_delta exceeds the natural value by 5 %), both tables, damping time 15245 and 3811 turns
  (natural sigma_delta kept). Strong: thresholds within 20 %. Weak: threshold ratio above 1.5 (a pure
  resistance gives 2, L1). Reported with it: spectrum of the line-density perturbation during the growth
  (no shot noise), the band that grows.
  Limits, stated now: the solver uses the same wake tables as the tracking, so it cannot test the wall
  model near 1 THz (A3) nor the table itself; it has no transverse plane; the grid adds its own diffusion,
  bounded by V0 (i) and (iv).
- VFP, runs (2026-12-27; `v23_analysis/s3conv/mech`: vfp.py, vfp_job.sh, vfp_v1.py, vfp_v1.log,
  s3_vfp_v1_20261227.png). Solver: shifts by cubic Lagrange interpolation (a first version with exact Fourier
  shifts gave negative densities down to -0.2 of the peak and was dropped before any designed run), damping
  step by the exponential of the Chang-Cooper operator. Grid 2304 x 864, z -48 to +62.6 mm (step 0.048 mm),
  delta +-1.6e-2 (step 3.7e-5, natural / 4.45); density at the box edge below 1e-14 of the peak. Run on CC
  (user, laptop memory): flash chains 927015 to 927023 (V0 i, V1), htc 927024 to 927027 (V2: n_s 4 and 16,
  both tables). State saved and continued (bit-identical to a straight run, tested).
  V0 (i): sigma_delta 1.6713e-4, +1.33 % of natural, limit 1 %: FAIL as written. The start (1.0e-3) leaves
  +0.68 % of decay at turn 61000, not counted when the criterion was written; the solver adds +0.65 %.
  sigma_z 0.6590 mm, +1.33 %. Damping time 15487 turns, +1.6 % (limit 2 %): pass. Minimum density -8e-3 of
  the peak. The design says a failed check stops the study: V1 and V2 were submitted with V0 and are reported;
  user decision on the check (proposal: rerun from the natural size, where no decay is left).
  V1 (last 2000 turns): T0.2 sigma_delta 1.4897e-3, -1.9 % of the tracking: pass. T0.4 6.467e-4, -10.4 %:
  FAIL as written by 0.4 point. Ratio 2.304 (tracking 2.104), so not the "below 1.2" outcome. The T0.4 state
  is a sawtooth, 0.56 to 0.86e-3, period 5584 turns; the window falls on its low part. Outside the designed
  metric: mean of turns 30000 to 61000, T0.4 7.118e-4 (-1.4 %), T0.2 1.4881e-3 (-2.0 %). The tracking at 1e6
  also has a sawtooth at T0.4 (0.70 to 0.80e-3), the tracking at 2.5e5 does not. sigma_z 4.169 and 6.242 mm,
  centroid +7.47 and +5.28 mm. Minimum density -1.9e-2 and -6.1e-2 of the peak.
  Reading (proposal): the step is present in the equation of the one-kick map without macroparticles;
  consistent with not a macroparticle or slicing artefact. r3 (one-kick map against distributed ring) waits
  for V2. V0 (ii), (iii), (iv) not run.
  V0 (i) rerun (design, written before the run; user 2026-12-27: "Ok for the proposal"). No wake, start at
  the natural size (sigma_delta 1.6494e-4, sigma_z 0.6504 mm), same grid, 61000 turns, same metric (last 2000
  turns). Pass: sigma_delta and sigma_z within 1 % of natural. Expected if the split above holds: +0.65 %.
  The damping time is the one of the first run (pass). A failure stops the study: V2 is then not read as a
  result, and the delta step is refined first. Name `v0i_nat`, three flash jobs.
  V0 (i) explained (derived 2026-12-27, before the rerun ends; `mech/explain.py`, explain.log,
  s3_explain_20261227.png). The linear no-wake map (kick, damping with noise, slip; n_s per turn) has an exact
  equilibrium (discrete Lyapunov equation): sigma_delta above natural by +0.568 % at n_s 1, +0.035 % at 4,
  +0.002 % at 16, that is (2 pi Qs / n_s)^2 / 8; sigma_z by the same factor; Qs 0.033860 at n_s 1. First run:
  map +0.568 % and decay left +0.674 % give +1.242 %, measured +1.327 %, rest +0.085 % (solver). The
  criterion took the continuous-ring value as the reference of a one-kick map. Prediction for the rerun:
  +0.57 to +0.65 %. Not checked: the same offset in a no-wake tracking run (its map places damping and
  noise differently).
  V0 (i) rerun result (2026-12-27, CC 931491 to 931493, `vfp/v0i_nat.npz`): sigma_delta 1.658827e-4, +0.572 %
  of natural; sigma_z 0.65414 mm, +0.575 %: PASS (limit 1 %). Against the map equilibrium (+0.568 %) the
  solver adds +0.004 %, so the +0.085 % left in the first run was decay (its damping time was 1.6 % long).
  Same value over turns 30000 to 61000. Minimum density -8.6e-3 of the peak, edge 3.5e-16. From here the
  no-wake reference of a run with n_s kicks per turn is natural times 1 + (2 pi Qs / n_s)^2 / 8.
  L44 emit_x (exploratory, same script): emit_x at 1e11 is the horizontal instability recorded above ("this
  table is unstable in x from 5e10", diagnostic K). Between steps it falls with an e-fold of 17100 to 18000
  turns (radiation: 15245); rising 200-turn blocks have rms mean_x / sigma_x 0.041 to 0.057 against 0.015 to
  0.020 in falling ones. Not explained: the 15 % gap to the radiation rate.
  Common cause of three criteria missed as written (V1 at 0.4 mm, L44 emit_x, and V0 by its reference): the
  2000-turn metric is shorter than the relaxation periods (5584 turns in sigma_delta at 0.4 mm, 5000 to
  15000 turns in emit_x). Proposal, for the user: metric over turns 30000 to 61000 for quantities that
  relax, fixed before the next run that uses it.
  User 2026-12-27: "do the necessary so that we can explain it, then fix it". Read as a go for the tests
  below; the metric change and the L44 consequence stay proposals until confirmed.
  Transverse damping under the wake (measured 2026-12-27 on L44, B42b and N0.2 runs, exploratory;
  `mech/tw_damping.py`). The map takes its damping from the lattice twiss, not from the table: partition
  1.0000 / 1.0000 / 1.9963, tau_zeta 15272.5 turns (+0.18 % of the 15245 used in the VFP solver), natural
  sigma_delta 1.64879e-4 (-0.04 %), emit e-fold in x and y 15244 turns. So the solver inputs hold. Measured
  e-folds: emit_x between steps 17100 turns at 1e11 (+12 %), 20300 at 2.5e11 (+33 %); the same in every
  emittance band from 30 to 140 nm and at 2.5e5 macroparticles (17060), so not a constant heating and not
  macroparticle noise (rate = a + D / emit fits D compatible with 0). emit_y: 14880 turns at 1e11 (-2.4 %),
  14500 at 2.5e11 (-4.9 %), pure exponential (residual 0.02 pm of 51). Both shifts grow with N and have
  opposite signs: x anti-damped by 7.1e-6 per turn at 1e11, y damped by 1.6e-6. Not explained.
  Rivals: (t1) the transverse wake (head-tail type rate at the residual chromaticity, or the saturated x
  instability); (t2) the longitudinal wake or the energy spread it builds (through the map chromatic terms,
  Q'' kept at Q' 0).
  Test D1 (design, before the run): 1e11, T0.2, map, equilibrium start, WAKE_COLUMNS=longitudinal, 1e6,
  window 10 sigma_z with dz 39.43 um (2000 slices, as L44), 20000 turns, seeds 1 and 2 (2 jobs, about 4 h
  from 12.5 h per 61000 turns). Metric: e-fold of emit_x and emit_y from the fit a exp(-t / tau) + c over
  turns 200 to 20000. t1 supported: both within 1 % of 15244. t2 supported: x above +6 % and y below -1.2 %
  (half the L44 shifts or more). Otherwise partial. Reported: sigma_delta, against L44 (the transverse wake
  should not change it).
  V0 (iv) (design above: T0.2, n_s 1, both grid steps halved, sigma_delta within 5 %): run now, with T0.4
  on the halved grid added (reported against the -1.4 % over turns 30000 to 61000; no criterion). Grid
  4608 x 1728; cost about 8 times a V1 run (the damping step scales as nd^2 nz), about 3 days on htc.
  Submitted 2026-12-27 from v23-winC (f224327, v23.9.6): D1 CC 932429, 932430; halved grid 932431 (T0.2),
  932432 (T0.4); no-wake rerun 931491 to 931493. Per-set values of the damping measurement: `mech/tdamp.py`,
  tdamp.log, s3_tdamp_20261227.png (emit_y -2.5 %, -2.5 %, -1.8 % at 1e11 and -5.6 %, -4.3 % at 2.5e11;
  emit_x +12.8 %, +13.3 %, +11.5 % and +34.4 %, +38.1 %).
  D1 result (2026-12-27, CC 932429, 932430, COMPLETED, 4.0 h; `d1/d1.py`, d1.log, s3_d1_20261227.png): with
  the longitudinal wake only, emit_x e-fold 15254 turns (seeds 15254.9, 15254.0; +0.07 % of 15244), emit_y
  15237 (15236.7, 15237.7; -0.04 %): t1 supported, t2 rejected. The damping shifts come from the transverse
  wake. Fit residuals 8e-5 nm and 1e-3 pm; fitted emit_x floor 0.0227 and 0.0229 nm (lattice twiss:
  0.02294). No horizontal instability without the transverse wake: emit_x falls from 0.51 to 0.154 nm
  (full wake: 58 and 78 nm at turn 19999), rms mean_x / sigma_x 0.001 (full wake 0.045). sigma_delta against
  L44 seeds 1 and 2: +0.11 % over turns 18000 to 20000, +0.51 % over turns 5000 to 20000 (sigma_z +0.11 %,
  +0.34 %); the D1 seeds differ by 0.14 to 0.28 %, two seeds per arm, not resolved further.
  Still open inside t1: which transverse term, and how a dipolar wake changes the damping of an incoherent
  emittance in y (-2.5 %) while x is unstable. `--wake_columns` takes all or longitudinal only; a test per
  plane (dipole_x alone, dipole_y alone) needs that option extended. Proposal, for the user.
  V0 (iv) result (2026-12-28, CC 932431, 932432, 8.3 and 8.8 h; `mech/vfp_v2.py`, vfp_v2.log,
  s3_vfp_v2_20261228.png). T0.2, n_s 1, grid 4608 x 1728: sigma_delta 1.5183e-3, +1.92 % of the base grid
  (1.4897e-3): PASS (limit 5 %). Against the tracking at 1e6 (1.5191e-3): -0.05 % (base grid -1.9 %); over
  turns 30000 to 61000 +0.2 %. The -1.9 % of V1 was the grid. T0.4 (no criterion): last 2000 turns 0.623e-3
  (-13.7 % of tracking, sawtooth phase), turns 30000 to 61000 0.7375e-3, +1.0 % of the tracking (0.7300e-3;
  base grid -2.5 %). The V1 miss at 0.4 mm (-10.4 %) is the 2000-turn window on the sawtooth: explained.
  V2, partial (n_s 4 complete, 927024 and 927025, 9.6 h; n_s 16 running, read at turn 55000 (T0.4) and
  35000 (T0.2), exploratory). n_s 4, last 2000 turns: T0.4 0.943e-3, T0.2 0.534e-3, ratio 0.567 (below 1.2:
  r3 supported as written). Over turns 30000 to 61000: 0.823e-3 and 0.896e-3, ratio 1.088 (n_s 1: 2.09;
  tracking 2.08). Both tables are sawtooth bursts at n_s 4: T0.4 0.56 to 1.15e-3, T0.2 0.49 to 1.16e-3
  (5000-turn blocks 0.66 to 1.04e-3); the steady 1.5e-3 state of the 0.2 mm table is gone. n_s 16 so far
  the same kind: blocks 0.65 to 1.08e-3 (T0.4), 0.72 to 1.00e-3 (T0.2). The 0.4 mm table also changes with
  n_s (bursts to 1.2e-3 against 0.9e-3 at n_s 1): the one-kick map differs from the distributed ring at
  both smoothings. Minimum density -5.0e-2 and -9.7e-2 of the peak at n_s 4 (n_s 1: -1.9e-2, -6.1e-2).
  Not yet a verdict: n_s 16 is not complete; the n_s 4 against 16 comparison "within 5 %" cannot be judged
  on the last 2000 turns of a sawtooth of +-40 % (metric decision pending with the user); and V0 (iv)
  showed grid convergence at n_s 1 only, while n_s 4 applies four times more interpolation steps per turn.
  V2g, grid check at n_s 4 (design, before the run): T0.2, n_s 4, grid 4608 x 1728, 61000 turns. Metric:
  5000-turn block means of sigma_delta from turn 10000. Holds on the grid: every block below 1.2e-3 (base
  grid 0.66 to 1.04e-3). Grid artefact: blocks at 1.4e-3 or above (one-kick state: 1.48 to 1.56e-3).
  Otherwise partial. Reported: burst range and period. Cost: 33 to 77 h (8.3 h at n_s 1 on this grid, 9.6
  h at n_s 4 on the base grid), CC htc, 16 cores, 8 GB (1.3 GB measured), limit 5 days.
  Submitted 2026-12-28 (design d734ba1): CC 979505 (`v2g_t02_ns4`).
  V2g result (2026-12-30; 979505 COMPLETED, 33.5 h, 1.3 GB; `mech/vfp_v2g.py`, vfp_v2g.log,
  s3_vfp_v2g_20261230.png). Halved grid, blocks from turn 10000 [1e-3]: 0.860 0.724 0.802 0.638 0.694
  0.694 0.592 0.747 0.868 0.853; largest 0.868e-3, below 1.2e-3: holds on the grid, as written. The
  one-kick state (1.48 to 1.56e-3) is absent on both grids. Base grid blocks: 0.659 to 1.036e-3.
  Reported: sawtooth bursts on both grids, at different turns (halved: 12308, 20223, 28701, 36779, 45170,
  50152, 53385; base: 18124, 27913, 39314, 43049, 48419); range over turns 30000 to 61000: 0.446 to
  1.066e-3 (base 0.486 to 1.157e-3); minimum density -8.4e-2 of the peak (base -9.7e-2).
  Limit found: the window mean over turns 30000 to 61000 is 0.745e-3 on the halved grid against 0.896e-3
  on the base grid, -16.8 %. The window holds 4 to 5 irregular bursts, so the part due to the grid and the
  part due to the burst sampling are not separated (one run per grid; block spread 1.0 and 1.3e-4).
  Consequence for V2: its 5 % comparisons (n_s 16 against n_s 4) are finer than this 17 %; the ratio
  T0.2 / T0.4 at n_s 4 (1.088, base grids) carries about 17 % per table (0.905 with the halved T0.2
  against the base T0.4; T0.4 is not run on the halved grid). The verdict "below 1.2, property of the
  one-kick map" stands on the absence of the 1.5e-3 state on both grids; the ratio is not known to 5 %.
  V2 result (2026-12-29; n_s 16 complete, 927026 and 927027, 32.8 and 46.8 h; `mech/vfp_v2.py`,
  vfp_v2.log, s3_vfp_v2_20261229.png; metric of 2026-12-28, turns 30000 to 61000). n_s 16: T0.4 0.857e-3,
  T0.2 0.891e-3. n_s 16 against n_s 4: T0.4 +4.1 %, T0.2 -0.6 %, both within 5 %: n_s 64 is not run.
  Ratio T0.2 / T0.4: 1.039 at n_s 16 (1.088 at n_s 4; 2.09 at n_s 1; tracking 2.08), below 1.2: r3
  supported. With the wake applied in 4 or 16 kicks per turn the 0.4 to 0.2 mm step is absent: it is a
  property of the one-kick map. Both tables are sawtooth bursts at n_s 16 (range over turns 30000 to
  61000: T0.4 0.59 to 1.31e-3, T0.2 0.61 to 1.12e-3; 5000-turn blocks 0.65 to 1.08e-3 and 0.72 to
  1.00e-3). On the last 2000 turns (not the metric) the ratio is 1.22 at n_s 16 and 0.57 at n_s 4: the
  window sits on the sawtooth.
  Limits: one solver, one intensity (1e11), one bunch (no seeds: deterministic); grid convergence at
  n_s above 1: V2g result above (holds; window mean -16.8 %); minimum density -5.5e-2 (T0.4) and -7.4e-2 (T0.2) of
  the peak at n_s 16. At T0.4 the distributed ring gives 13 to 17 % more sigma_delta than the one-kick
  runs (0.823 and 0.857e-3 against 0.712e-3; tracking 0.730e-3): the one-kick map also differs from the
  ring at 0.4 mm, in the other direction. Not tested: tracking with the wake split along the ring.
  Stop after V2, as designed. V3 and the consequence for the tracking (validity of the one-kick wake)
  wait for the user.
- N0.2 final (2026-12-28; 4e6 runs 909882 to 909884, COMPLETED, 50 to 57 h; `n02/n02.py`, n02.log,
  s3_n02_20261228.png). 0.2 mm: sigma_delta 1.5666e-3 (2.5e5), 1.5191e-3 (1e6), 1.5201e-3 (4e6); 4e6 against
  1e6 +0.06 % (e 0.41 %), sigma_z +0.05 % (0.35 %). Line through the three points: b / 1e6 1.9 % of a, below
  3 %: PASS as written; the line does not fit (chi2 14.7, 1 degree of freedom): 2.5e5 is high and 1e6
  equals 4e6, so the dependence is faster than 1 / N, as at 0.1 mm (T2). The two-point line had predicted
  1.5070e-3 at 4e6. Converged in N at 1e6 at 0.2 mm. Second instrument: the grid solver without
  macroparticles gives 1.5183e-3 (-0.05 %).
  0.4 mm: FAIL as written stays (2.5e5 against 1e6 +12.8 %, e 2.9 %). Explained in part: over turns 30000
  to 61000 the grid solver gives 0.7375e-3 and the 1e6 tracking 0.7300e-3 (+1.0 %), so 1e6 is at the
  no-noise value; 2.5e5 is too few at 0.4 mm. Why 2.5e5 does not oscillate: not examined.
  Outcome for the ladder step: the one-kick map has the 0.4 to 0.2 mm step (factor 2.08) independent of
  macroparticles, slices and grid, by two methods. Whether the ring has it is the V2 question above.
- User decisions 2026-12-28 ("ok for the five"):
  (1) Metric: for quantities that relax (sawtooth or burst), the mean over turns 30000 to 61000 replaces
  the last 2000 turns, from here on and for the V2 verdict (n_s 16 not yet complete when this was fixed).
  Steady quantities keep the last 2000 turns. Results already judged keep their verdict as written, with
  the long-window value beside it.
  (2) Slice rule adopted with m = 5.3 (the step from m 5.27 to 10.5 is within e; 5.3 is on the finer
  side of the tested 5.27); default dz from the table smoothing, benchmark B42f (design above).
  Changes to the design of 2026-12-27, written before the test: the header key is `wake_sigma_m`, which
  the budget v26_2 tables already carry, in place of a new `smoothing_min_m`; the header written by
  rf_scaling.py was not valid YAML (unquoted comment), so astropy read no key from it: the comment is
  now quoted. Existing tables keep their bytes and are resolved by sha256. The default is resolved in
  `_collective_` (where the wake file default is set); the damper without wake still requires WAKE_DZ.
  B42f as run (`tests/test_wake_default_dz.py`, local): (i) every table of `wake_scaled/` and
  `heb_wake_total.csv`: 0.4 mm / 5.3 = 75.47 um, `_s0.6` 113.21 um, `_rw0.2` 37.74 um, `_rw0.1` 18.87 um,
  by name; (ii) the budget table by its header, 75.47 um; (iii) a table written now by rf_scaling.py
  with the RW term at 0.2 mm: header read as ECSV, 37.74 um, wake columns equal to the repository
  `_rw0.2_grw` table; (iv) a copy of a table with one byte changed is refused (KeyError). Run smoke
  (2000 particles, 3 turns): without WAKE_DZ and with the `_rw0.2` table the log and the inputs give
  37.74 um; with WAKE_DZ 3.943e-5 unchanged; damper alone without WAKE_DZ refused.
  B42f result (2026-12-28): PASS, (i) 33 tables, (ii) 1 budget table, (iii) new table 37.74 um and columns
  equal, (iv) refused. Smoke: default 2090 slices over +-39.43 mm, width 37.74 um, inputs wake_dz
  3.7735849e-5; explicit 2000 slices, 39.43 um; damper alone refused with its message. f79e779, v23.9.8.
  Not done: `beta_avg` still resolves tables written by rf_scaling.py by sha256, so a new table needs
  its entry in `wake_table.BETA_AVG` as before.
  (3) KNOWN_ISSUES 41 fix: `rf_scaling.py` default grid rw; tag after the fix. Done: e06c703, v23.9.7; four
  tables rebuilt (two with the default, two with --grid upstream) bit-identical to the repository files.
  (4) Test per plane, D2 below; `--wake_columns` gains longitudinal+dipole_x and longitudinal+dipole_y.
  (5) L44: the matched-start 1e11 runs are not listed as biased. sigma_delta, sigma_z and emit_y agree
  within e; emit_x differs on a sawtooth whose 2000-turn mean has 15 to 51 % seed noise, and over turns
  30000 to 61000 the two starts give 74.7 and 72.7 nm.
- Test D2 (design, before the run): as D1 (1e11, T0.2, map, equilibrium start, 1e6, window 10 sigma_z, dz
  39.43 um, 20000 turns, seeds 1 and 2), two arms: X = longitudinal+dipole_x, Y = longitudinal+dipole_y
  (4 jobs, about 4 h each). Both arms have the ChromaticFrame pair around the wake, which D1 did not have
  (KNOWN_ISSUES 36), so the frame is tested with them. Metric: emit_y e-fold from a exp(-t / tau) + c over
  turns 200 to 20000; emit_x the same when it stays below 1 nm, else the median fall rate of 200-turn
  blocks (`tdamp.py`). Readings for the emit_y shift (-2.5 % with the full wake): (y1) from the vertical
  wake: arm Y below -1.2 % and arm X within 0.5 % of 15244; (y2) from the horizontal wake or the horizontal
  blow-up: arm X below -1.2 % and arm Y within 0.5 %; both arms within 0.5 %: needs both planes together
  or the frame is not the cause either, partial; else partial. For emit_x: the horizontal instability and
  the slower fall come from dipole_x alone if arm X goes above 10 nm and arm Y follows radiation damping
  within 1 %. Local smoke of both choices (2000 particles, 3 turns): columns as asked, frame present.
  Submitted 2026-12-28 from the CC worktree xsuite_heb.v23-d2 (92ec15b): X 980298, 980299; Y 980300,
  980301.
  D2 result (2026-12-28, COMPLETED, 2.2 to 2.4 h, f_out_window 0, no particle lost; `d2/d2.py`, d2.log,
  s3_d2_20261228.png):
  emit_y readings: partial as written. Arm X: emit_y e-fold 14715 turns (seeds 14726, 14703; -3.47 % of
  15244; full wake over the same turns -3.23 %), so the shift needs no vertical wake: y1 rejected. Arm Y
  has no e-fold to compare: emit_y rises from 51 pm to 80 nm by turn 300 (vertical instability, rms
  mean_y / sigma_y 0.080, 0.079), so the second half of y2 cannot be read. The design did not foresee it.
  emit_x reading: fails as written. Arm X: emit_x reaches 118 nm (full wake 119 nm), rms mean_x / sigma_x
  0.044, 0.046 (full wake 0.044, 0.046): the horizontal instability needs dipole_x and the longitudinal
  wake only. Arm Y: emit_x stays below 0.512 nm, e-fold 14920 turns (14942, 14899; -2.12 %, limit 1 %),
  floor 0.0248 and 0.0255 nm (D1 0.0227, 0.0229). emit_x fall in arm X: +5.56 % (median fall rate; full
  wake over the same turns +8.4 %, seeds +10.6 and +6.1 %).
  New, outside the design: (n1) dipole_y alone is unstable in y at 1e11 and the full wake is not: emit_y
  at turn 300 is 75 nm in arm Y and 50.5 pm with the full wake. (n2) The plane without its wake falls
  faster than in D1 in both arms (emit_y in arm X -3.1 and -3.3 % against D1 at turn 19999, same seed;
  emit_x in arm Y -1.3 and -1.4 %), and the difference opens when the other plane blows up (emit_y arm X
  / D1 - 1: -8e-6 at turn 100, -1.1e-4 at 150, -9e-4 at 500). The frame pair is present from turn 0 in
  both arms, so the frame at the starting beam size is not the cause.
  Explanation of n1 (exploratory, `d2/d2_tunes.py`, d2_tunes.log, s3_d2_tunes_20261228.png): Landau
  damping from the amplitude detuning of the map (det_xx -3.14e5, det_yy -5.16e5, det_xy -6.55e5, det_yx
  -6.54e5 1/m, study 1). Derived: mean dQy = det_yx emit_x = -0.075 at 115 nm, with a spread of the same
  size for an exponential action distribution. Measured (per-particle tunes, 4000 particles, seed 1):
  with the full wake and in arm X the rms of qy goes from 0.0003 to 0.070 and the mean shifts by -0.067
  at the chunk of turn 100 (predicted mean -0.075 at turn 200). The vertical centroid of arm Y grows with
  an e-fold of 21.0 turns over turns 60 to 200, 7.6e-3 in tune units, 9 times below that spread. With the
  full wake the vertical centroid follows arm Y up to turn 100 (3.9 um against 3.4 um) and falls to 0.2 um
  by turn 120, when the horizontal blow-up has spread the vertical tune (x grows first). Strength:
  consistent in size and in time; not yet tested by removing the detuning. The own-plane spread at
  saturation is 0.036 in x (arm X, full wake) and 0.037 in y (arm Y), against Qs 0.0338: noted, not
  examined.
  n2 is unexplained. Amplitude detuning alone changes no action. Constraint: it starts with the blow-up
  of the other plane and lasts while that plane is large.
- Test D3 (design, before the run): amplitude detuning off (DETUNING=0), else as D2 (1e11, T0.2, map,
  equilibrium start, 1e6, window 10 sigma_z, dz 39.43 um, 20000 turns, seeds 1 and 2), two arms: A = full
  wake (WAKE_COLUMNS all), B = longitudinal+dipole_x. No code change; CC worktree xsuite_heb.v23-d2.
  Reading for n1 (arm A): Landau damping by the cross detuning supported if emit_y goes above 1 nm before
  turn 2000 in both seeds; rejected if emit_y stays within 1 % of the D1 curve over turns 0 to 2000 while
  emit_x is above 10 nm; else partial. Reading for n2 (arm B): the detuning carries the faster fall if the
  emit_y e-fold (fit over turns 200 to 20000) is within 0.5 % of 15244 while emit_x is above 10 nm; it does
  not if the e-fold stays below -1.2 %; else partial. An arm where emit_x stays below 10 nm is void.
  Confound, stated: without det_xx the horizontal blow-up may saturate elsewhere or not at all; reported:
  emit_x maximum, f_out_window, particles lost, tune spreads.
  Submitted 2026-12-28 (92ec15b): A 983870, 983871; B 983872, 983873.
  D3 result (2026-12-28): void, all four FAILED after 22 min. Without the amplitude detuning the
  coordinates become non-finite between turns 400 and 500 in both arms and both seeds, with 0.58 to 0.68
  of the particles outside the wake window by turn 400. This is the stated confound: the blow-up does not
  saturate without the detuning. No reading for n1 or n2. The log says "turns up to 400 written" but the
  output file holds no bunch data (`output_combined.h5` with inputs only, an `.h5.tmp` without the bunch
  group): the turns before a non-finite stop are lost. Defect to triage, not fixed here.
- Test D3b (design, before the run; deviation from D3: turns only): arm A of D3 (full wake, DETUNING=0),
  TURNS=400, so that the run ends before the non-finite stop and writes its turns; seeds 1 and 2. Reading
  for n1 as in D3 on turns 0 to 400: supported if emit_y goes above 1 nm in both seeds; rejected if emit_y
  stays within 1 % of the D1 curve while emit_x is above 10 nm; else partial. Limit, stated: by turn 400
  most particles are outside the wake window, so a late vertical growth can be cut short; f_out_window is
  read at the turn emit_y leaves the D1 curve. n2 is not addressed: it needs the horizontal blow-up
  bounded with the cross terms det_xy, det_yx alone set to zero, which the code cannot do (proposal for
  the user).
  Submitted 2026-12-28 (92ec15b): 984140, 984141.
  D3b result (2026-12-28, COMPLETED, 22 min; `d3b/d3b.py`, d3b.log, s3_d3b_20261228.png): n1 partial as
  written. emit_y stays below 1 nm (max 57.9 and 51.5 pm), and it leaves the D1 curve by more than 1 % from
  turns 112 and 131 (-14 to +14 %, -32 to +2 %) with emit_x above 10 nm from turns 98 and 96. The stated
  limit applies: emit_x reaches 74 um (no saturation, no aperture on the map), sigma_z 27 m at turn 399,
  and the fraction outside the wake window jumps from 0 to 0.43 to 0.58 at turns 142 to 150, which ends the
  wake kick for half the bunch. Exploratory, vertical centroid (max |mean_y| per 20 turns, seed 1): without
  the detuning it keeps the growth of the dipole_y arm of D2 through turn 140 (3.95, 10.9, 28.9 um at
  turns 80, 100, 120 against 3.35, 12.0, 32.1 um), where with the detuning it falls to 0.22 um at turn 120;
  it stops growing at 36 um when the bunch leaves the window. Seed 2 alike (14 um). Reading: consistent
  with Landau damping from the cross detuning, on the centroid over turns 100 to 140 only; the criterion
  on emit_y could not be met in a run whose horizontal blow-up is unbounded. A clean test needs det_xx and
  det_yy kept and det_xy, det_yx set to zero (not in the code; proposal for the user). It would also
  address n2.
- User decision 2026-12-29 ("ok for both"): (1) option to switch off the cross detuning terms alone,
  test D4 below; (2) fix of the turns lost at a non-finite stop, KNOWN_ISSUES 45, benchmark B45 below.
- KNOWN_ISSUES 45, cause (read in the code and in the D3 run state, 983870): at a non-finite stop every
  rank calls `_write_turns`, then raises. The write is on rank 0 alone (`_append_turns`: copy of the file,
  append, fsync, replace); ranks 1 to 3 return from the gather, raise, and `run_simulation.py` aborts the
  communicator while rank 0 still writes. Evidence: error files of ranks 1, 2 and 3 only, the window
  warning of rank 0 printed (it comes just before the append), `output_combined.h5` untouched since the
  start and an `.h5.tmp` cut short. The checkpoint path has the same call and is safe by its order only
  (the collective gather of the checkpoint follows the write).
  Fix: `_write_turns` ends with a barrier, so no rank leaves it before rank 0 has replaced the file.
  Benchmark B45 (criterion before the run): rerun of 983870 (D3 arm A, seed 1, DETUNING=0, TURNS=20000)
  on the fixed code, CC flash. Pass: the job fails on non-finite coordinates, `output_combined.h5` has
  `turns_written` equal to the turn named in the error message, the turn index 0 to that turn - 1, bunch
  datasets of that length, and no `.h5.tmp` is left. Reported: emit_x, emit_y and sigma_z over turns 0 to
  399 against 984140 (D3b, same inputs and seed, TURNS=400).
  Fix 3a207f8. Local smoke (2 ranks, 2000 particles, 3 turns): turns written, run completes. B45
  submitted 2026-12-29 from the CC worktree xsuite_heb.v23-d4 (47fa481): 992051.
  B45 result (2026-12-29, FAILED after 21 min on non-finite coordinates in turns 400 to 500, as it must;
  `d4/d4.py`, d4.log): PASS. `turns_written` 400, turn index 0 to 399, bunch datasets of 400 turns, no
  `.h5.tmp` left; the error is now raised on rank 0 too. emit_x, emit_y and sigma_z over turns 0 to 399
  are bit-identical to 984140. Fixed in v23.9.9.
- Test D4 (design, before the run): `--detuning_cross 0` (new, `DETUNING_CROSS=0`: det_xy and det_yx set
  to zero, det_xx and det_yy kept), else as D2 (1e11, T0.2, map, equilibrium start, 1e6, window 10
  sigma_z, dz 39.43 um, seeds 1 and 2). Arm A = full wake, 2000 turns; arm B = longitudinal+dipole_x,
  20000 turns. With chromaticity zero and no coupling on the map, the cross detuning is the only term
  through which the size of one plane reaches the tunes of the other.
  Expected from the analysis of D2: the own-plane terms bound the horizontal blow-up near 118 nm as in D2
  (det_xy emit_y is 3e-5 in tune units at 51 pm, without weight there). In arm A the vertical tune spread
  stays at the own-plane value, det_yy emit_y = 2.6e-5 at 51 pm, against a vertical growth rate of 7.6e-3
  (D2 arm Y), so the vertical instability of arm Y is expected (emit_y 80 nm by turn 300).
  Reading for n1 (arm A): Landau damping by the cross detuning supported if emit_y goes above 1 nm before
  turn 2000 in both seeds; rejected if emit_y stays within 1 % of the D1 curve over turns 0 to 2000 while
  emit_x is above 10 nm; else partial.
  Reading for n2 (arm B): the cross detuning carries the faster fall of the plane without wake if the
  emit_y e-fold (fit over turns 200 to 20000, as D1) is within 0.5 % of 15244 while emit_x is above 10 nm;
  it does not if the e-fold stays below -1.2 % (D2 arm X: -3.47 %); else partial. If it does not, the next
  candidate is the frame pair at large horizontal amplitude (its zeta term), to design then.
  Void: an arm with emit_x below 10 nm, with f_out_window above 1e-4, or stopped on non-finite
  coordinates. Reported: emit_x maximum against D2, vertical centroid against D2 arm Y, per-particle tune
  spreads at the chunk of turn 100, particles lost.
  Option 47fa481. Local smoke (2 ranks, 2000 particles, 3 turns): det_xx -3.153e5, det_yy -5.149e5,
  det_xy and det_yx 0 in the log, `inputs/detuning_cross` False. Submitted 2026-12-29 (47fa481): A
  992052, 992054; B 992053, 992055.
  D4 result (2026-12-29, COMPLETED, A 40 and 58 min, B 4.3 h; no void: emit_x max 117 to 120 nm (D2 118),
  f_out_window 0, no particle lost; log: det_xy and det_yx 0; `d4/d4.py`, d4.log, s3_d4_20261229.png):
  n1 supported. Arm A: emit_y goes above 1 nm at turns 192 and 209 and reaches 75.8 and 76.2 nm (arm Y of
  D2: 80 nm; full wake with the cross terms: 50.5 pm at turn 300). The vertical centroid follows arm Y
  (max |mean_y| per 20 turns, seed 1, turns 100, 120, 140: 11.0, 33.7, 70.8 um against 12.0, 32.1, 63.1 um;
  with the cross terms 3.7, 0.22, 0.21 um). Per-particle tunes at the chunk of turn 100 (seed 1): qy rms
  0.013 and mean -0.008 in arm A (own-plane term, the vertical blow-up has started; 0.070 and -0.067 with
  the cross terms); qx rms 0.036 in all arms with dipole_x. The full wake is stable in y at 1e11 on the map
  because the horizontal blow-up spreads the vertical tune through det_yx: shown by removing the term.
  n2: the cross detuning does not carry the faster fall. Arm B: emit_y e-fold 14706 turns (14713, 14700),
  -3.53 % of 15244, against -3.47 % with the cross terms (D2 arm X) and -0.04 % in D1; emit_y / D1 - 1 at
  turn 19999 -3.15 and -3.30 % (D2: -3.14, -3.29 %), -1.1e-4 at turn 150 and -9.5e-4 at 500 as in D2. In
  arm B the vertical tunes have no spread (rms below 5e-5) and the fall is the same: no tune effect.
  n2 stays unexplained. Remaining path, by reading the line (candidate, not shown): the ChromaticFrame
  pair wraps the whole wake element, the longitudinal kick included, so delta changes between the two
  frames and the pair is not an inverse; its zeta term grows with the horizontal amplitude. To derive
  next, then test.
- User decision 2026-12-29: "Add the issues. Investigate, explain and fix", for the new findings and for
  the decisions that waited (consequence of V2 for the tracking; V3). KNOWN_ISSUES 46 (one-kick wake) and
  47 (faster fall of the plane without its wake) added, open.
- E47, localisation of issue 47 (design, before the runs; exploratory in size: CC flash, 2.5e5
  macroparticles, 4 ranks, seed 1, 2000 turns (first written for the laptop at 5e4; moved before any
  result, user rule of 2026-12-29: fast jobs on the flash partitions); else as D2: 1e11, T0.2, map, equilibrium start, window 10 sigma_z, dz
  39.43 um). Paired arms, same seed: L = longitudinal; LX = longitudinal+dipole_x; LX0 = LX without the
  ChromaticFrame pair (scratch driver that appends the wake element bare; no repo code change).
  Metric: emit_y / L - 1 at turn 1999 (1e6 runs: -0.43 %, both seeds, D2 against D1).
  Prerequisite: LX gives between -0.21 and -0.86 % (factor 2 around the 1e6 value) with emit_x above
  10 nm; else the size is too small and the test is void. Reading: the frame pair is the path if the LX0
  value is within 10 % of zero relative to LX (|LX0| < 0.1 |LX|) with emit_x above 10 nm; it is not if
  |LX0| > 0.5 |LX|; else partial. Stated limit: without the frame the wake kicks with the optics of the
  closed orbit (issue 36), a different horizontal kick at Q' 0 by the second-order terms only.
- T46, issue 46 in tracking (design, before the runs). Option `--wake_split 1` (`WAKE_SPLIT=1`, new): one
  wake kick after every map segment, weight segment length / circumference, in place of one kick at the
  line end; longitudinal column only for this test (the transverse kicks need the optics and the frame of
  each kick point: part of the fix if the test confirms). Segments from `MAP_CUTS=ip_2:...:ip_8` (ip_k
  every 11331 m): 8 arcs, with the kick point and the cavities 11 segments, 10 of them with length. The RF
  stays at the cavities (the solver spread it with the wake; Qs 0.034, so the lumped RF should not matter:
  tested here with it).
  Runs: 1e11, map, equilibrium start, 1e6, window 10 sigma_z, WAKE_COLUMNS=longitudinal, 61000 turns,
  T0.2 (dz 39.43 um) and T0.4 (dz from the table, rule 5.3). Arms: S = cuts with WAKE_SPLIT=1, seeds 1
  and 2 per table; C = same cuts with one kick, seed 1 per table (control of the segmentation). 6 jobs.
  Metric (decision of 2026-12-28): sigma_delta over turns 30000 to 61000.
  Control: arm C within 3 % of the one-kick runs without cuts (T0.2 1.5185e-3, T0.4 0.7300e-3, full
  wake; the longitudinal-only D1 differs from the full wake by 0.5 %); else the segmentation itself moves
  the state and the test is void.
  Reading, as V2: ratio sigma_delta(T0.2) / sigma_delta(T0.4) of arm S below 1.2: issue 46 confirmed in
  tracking (the step is a property of the one-kick map); above 1.5: the step holds with the wake spread
  over 10 kicks and the solver result is not reproduced (solver or RF spreading in question); between:
  partial. Reported: arm S against the solver at 4 and 16 kicks (0.82 to 0.86e-3 and 0.89 to 0.90e-3),
  burst range, f_out_window, 5000-turn blocks.
  Option fcf2ff1. Smoke on CC flash before the six runs (1e5 macroparticles, 300 turns, the cuts, split
  on): 998824.
- E47 submitted 2026-12-29 (CC flash, worktree xsuite_heb.v23-t46, fcf2ff1; the LX0 driver and its job
  script are untracked copies in that worktree): L 998821, LX 998822, LX0 998823.
- V3 submitted 2026-12-29 on the user's go, as designed, in the form V2 retains: n_s 4 (16 equals 4
  within 5 %), base grid, 61000 turns; populations 1, 2, 3, 5, 7, 10 e10, tables T0.4 and T0.2, damping
  time 15245 and 3811 turns; 22 jobs (998829 to 998850; names `v3_<table>_ns4_n<N>_tau<tau>`), the two
  1e11 runs at 15245 turns being 927024 and 927025. Metric window for "exceeds the natural value by
  5 %": turns 30000 to 61000 (decision of 2026-12-28), fixed here before any result. Stated limit: the
  grid check at n_s 4 (V2g, 979505) is not finished; V3 is read with its outcome.
- E47 result (2026-12-29, COMPLETED, 20 to 21 min each; `e47/e47.py`, e47.log, s3_e47_20261229.png):
  prerequisite met (LX -0.433 % at turn 1999, the 1e6 value; emit_x max 120 nm). LX0, without the frame
  pair: -0.457 %, ratio to LX 1.06, emit_x max 122 nm: the frame pair is not the path. Same onset in both
  (-1.1e-5 at turn 100, -1.0e-4 at 150, -9.2e-4 and -9.9e-4 at 500). Reported: sigma_delta against L over
  turns 500 to 2000 is -0.47 % with the frame and +0.47 % without.
  Ruled out so far for issue 47: cross detuning (D4), frame pair (E47). Left on the map between the
  horizontal amplitude and the vertical emittance: the dispersion shifts and the segment matrices
  (lattice matrix over map matrix, which carry the lattice coupling and the placement of the radiation
  terms), and the excitation.
- T46 smoke (998824, COMPLETED, 1e5 macroparticles, 300 turns): 11 segments, weights 0.1250 x 6, 0.1139,
  0.0110, 0.0001, 0.1250 (sum 1); mean_z stays at the equilibrium (6.1 to 6.8 mm, start 6.5 mm), so the
  total loss is kept. Exploratory: sigma_delta stays at 0.99 to 1.00e-3 over 300 turns where the one-kick
  run L of E47 grows to 1.14e-3 by turn 250. 17 s per 100 turns at 1e5: about 29 h for 61000 turns at 1e6.
- E47b, second localisation of issue 47 (design, before the runs; as E47: CC flash, 2.5e5, seed 1, 2000
  turns, pairs L and LX). Pair D: `--dispersion 0` (no dispersion shifts, no segment matrices; untracked
  copy of the job script with the flag). Pair N: GAUSSIAN_NOISE=0 (mean radiation only).
  Metric: emit_y(LX) / emit_y(L) - 1 at turn 1999 within each pair (E47: -0.433 %). An arm where emit_x of
  LX stays below 10 nm is void. Reading D: the dispersion terms or the segment matrices are the path if
  |gap| < 0.043 %; they are not if |gap| > 0.22 %; else partial. Reading N: the gap is in the damping
  if |gap| > 0.22 % without noise; in the excitation if |gap| < 0.043 %; else partial.
  Submitted 2026-12-29 (fcf2ff1, flash): D pair 999064 (L), 999065 (LX); N pair 999066, 999067.
- T46 submitted 2026-12-29 (fcf2ff1, htc, limits 60 h split and 36 h control): T0.2 split 999068, 999069,
  control 999070; T0.4 split 999071, 999072, control 999073.
- E47b result (2026-12-29; `e47b.py`, figure `s3_e47b.png`). emit_y gap at turn 1999: E47 -0.433 %,
  dispersion off -0.431 %, quantum noise off -0.439 %; emit_x of LX 117 to 120 nm in the three pairs (no
  arm void). As written: D, the dispersion terms and the segment matrices are not the path; N, the gap is
  in the damping. Reported: sigma_delta of LX against L over turns 500 to 2000 is -0.47 % (E47), +1.44 %
  (dispersion off), -2.06 % (noise off) while the gap stays the same: the gap does not go through the
  energy spread.
- Issue 47, analysis (2026-12-29, written after E47 and E47b were read; `hq47.py`, figure `s3_hq47.png`).
  Candidate: the quadrupole radiation term of the map (step 7, HQ; `QuadRadiationLoss`). A particle of
  actions J_x, J_y loses K (S_x J_x + S_y J_y) more per turn; the photon is along the motion (angles
  kept), so px and py scale with the momentum and both emittances damp faster by dr = K (S_x emit_x + S_y
  emit_y) / E0 per turn. For a run W against its longitudinal-only reference L (same seed), D = emit(W) -
  emit(L) in the plane without wake follows D(n + 1) = D(n) (1 - r) - [dr_W(n) - dr_L(n)] emit_W(n), r =
  1 / 15244. No free parameter: K from `radiation_constant`, S_x 182.38 and S_y 132.00 1/m from
  `quad_sums` on the 4d twiss of the lattice (I2 5.824e-4 1/m): extra damping over radiation 3.13e-4 per
  nm of emit_x and 2.27e-4 per nm of emit_y (3.8 % at 120 nm in x, 1.8 % at 80 nm in y).
  Tracking over prediction, gap at the last turn: E47 0.979, dispersion off 0.993, noise off 0.998 (2000
  turns, 2.5e5); D2 dipole_x seeds 1 and 2 (1e6, 20000 turns, against D1): -3.141 % against -3.168 %
  (0.991), -3.292 % against -3.341 % (0.985); D2 dipole_y, emit_x: -1.337 % against -1.297 % (1.031),
  -1.399 % against -1.310 % (1.068). The seven curves follow the prediction over the whole run. Status:
  consistent with the HQ term as the cause, post hoc for the three flash pairs, the D2 runs a second data
  set; not yet shown by switching the term off, and not compared with the lattice in this regime (the HQ
  benchmark of step 7 checked the energy loss and the longitudinal plane, not the transverse damping at
  large action).
- E47c, switch-off test (design, before the runs; as E47: CC flash, 2.5e5, seed 1, 2000 turns, pair L and
  LX). The quadrupole sums S_x, S_y, S_D of the map set to zero through a driver that replaces `quad_sums`
  in `utilities62` (I2 kept); no change of the repository code. Metric: emit_y(LX) / emit_y(L) - 1 at turn
  1999. Void if emit_x of LX stays below 10 nm. Reading: the HQ term is the cause if |gap| < 0.043 %; it
  is not if |gap| > 0.22 %; else partial.
  Submitted 2026-12-29 (fcf2ff1 with the untracked driver, flash): L 1000079, LX 1000080.
- E47c result (2026-12-29; `e47b.py`, figure `s3_e47b.png`). With the sums at zero the gap is +0.018 % at
  turn 1999 (largest |gap| over the run 0.019 %; -0.433 % with the term); emit_x of LX 120.4 nm, not void.
  As written: the HQ term is the cause. Check that the driver acted: mean_z of LX moves by -86 um
  against the run with the term (L: -4.6 um), the extra loss of the blown-up beam.
  KNOWN_ISSUES 47 explained: the faster damping of the plane without wake is the quadrupole radiation of
  the blown-up plane, a term the map carries by design (step 7). Not a defect of the code path. Open: the
  same quantity on the lattice (transverse damping at large action was not part of the HQ benchmark);
  whether issue 47 closes as explained or waits for that comparison is a user decision.
- User decision 2026-12-29: issue 47 stays open until the lattice comparison is done; the question is
  whether the effect is physical.
- LQ47, lattice comparison (design, before the runs; CC flash). Question: does the element-by-element
  lattice with mean radiation damp the vertical emittance faster when the horizontal emittance is large,
  by the amount the map term gives? No wake (the blow-up is replaced by a start at a large horizontal
  emittance): 20 GeV, 800 MHz, Q' 0, WAKE=0, IBS=0, GAUSSIAN_NOISE=0 (mean radiation), BUNCH=matched,
  5e4 macroparticles, seed 1, 2000 turns, MOMENTS=0, COMPUTE_TUNES=0. A driver multiplies the horizontal
  start emittance alone by s (same normalised draws in every arm; no change of the repository code).
  Arms: origin lattice and map, s = 1, 60, 240 (emit_x 0.5, 30, 120 nm; emit_y 51 pm). 6 runs.
  Metric, within each origin: g_s(n) = emit_y(s) / emit_y(1) - 1 and its change between turns 500 and
  1999, G_s (the difference removes a start transient; 2000 turns are 0.13 damping times). Prediction
  (`hq47.py` formula with the emit_x of each run): G_240 about -0.33 %, G_60 about -0.08 %.
  Control: map G_240 within 5 % of the prediction, else void. A lattice arm that loses more than 0.1 %
  of its particles is void. Reading at s = 240: the lattice has the effect and the map is faithful if
  lattice G / map G is within 0.8 to 1.2; the map term overstates it if below 0.5; else partial. Reported:
  the same ratio at s = 60, g at turn 100 (start transient, nonlinear fields at 3.5 mm rms), emit_x of
  each arm. Limit known before the runs: lattice and map both use the xtrack radiation model (photon
  along the motion); the comparison tests the map term against the element-by-element integration, the
  literature check covers the physics itself.
  Submitted 2026-12-29 (fcf2ff1 with the untracked driver, flash): lattice s 1, 60, 240: 1015748 to
  1015750; map: 1015751 to 1015753.
- LQ47 result (2026-12-29). Map control met: G_240 -0.348 % against -0.344 % predicted (1.012); G_60
  -0.086 % against -0.085 % (1.004); no loss on the map. Lattice: no reading.
  (a) s = 240 (1015750, 200 turns written): void, 45 % of the particles lost in the first 20 turns (50000,
  45502, 30619, 28189, 27494 alive at turns 0, 2, 5, 10, 20; 27262 at turn 199); the survivors have emit_x
  45 nm. The lattice does not hold a Gaussian beam of 120 nm at 20 GeV with Q' 0: the saturated state of the
  map runs at 1e11 (117 to 120 nm) lies beyond what the lattice keeps. One run, no wake, matched start;
  whether the limit is the dynamic aperture or an aperture element is not shown.
  (b) s = 1 and 60 (1015748, 1015749): cancelled by the stall check, the first 100 turns took more than
  1380 s. Measured on s = 240: 1100 s per 100 turns with 27000 particles alive (4 x 8 cores, omp), against
  my estimate of 0.5 s per turn from the 1e6 runs on 4 x 28 cores. The resubmitted s = 240 job (1015907)
  was cancelled by hand, the arm being void.
  (c) Found in passing, KNOWN_ISSUES 48: after a particle loss the statistics of every later chunk count
  the lost particles again at the in-chunk turns before their loss (n_alive 50000, 49158, 45502 at turns
  100, 101, 102, equal to turns 0, 1, 2): the reused monitor keeps their rows of the previous chunk.
- LQ47b (design, before the runs; a new specification after LQ47, for the two reasons above). As LQ47
  with: s = 1, 10, 20 (emit_x 0.5, 5, 10 nm; a Gaussian beam of 10 nm has 6e-5 of its particles beyond the
  action of 98 nm that 55 % survival at 123 nm implies, an estimate from one run), 2e4 macroparticles,
  4000 turns, lattice on htc (limit 36 h), map on flash. Metric: G_s, the change of g_s between turns 500
  and 3999. Prediction: G_20 about -0.065 %, G_10 about -0.03 %. Control: map G_20 within 5 % of the
  prediction. A lattice arm that loses more than 0.1 % of its particles is void. Reading at s = 20:
  faithful if lattice G / map G is within 0.8 to 1.2; the map term overstates if below 0.5; else partial.
  Reported: the same ratio at s = 10 (linear in emit_x if both hold), g at turn 100.
  Submitted 2026-12-29 (fcf2ff1 with the untracked driver): lattice s 1, 10, 20: 1015930 to 1015932 (htc);
  map: 1015933 to 1015935 (flash).
- LQ47b result (2026-12-30; six runs COMPLETED, lattice 5 h 51 to 6 h 10, map 14 to 15 min; `lq47/lq47b.py`,
  lq47b.log, lq47b_posthoc.log, s3_lq47b_20261230.png). Control met: map G_20 -0.0612 % against -0.0606 %
  predicted (1.009). Lattice arms valid: loss 0, 0 and 0.025 % (5 of 20000 at s 20). Lattice G_20
  -0.0872 %, lattice over map 1.43: partial as written. At s 10: lattice -0.0266 %, map -0.0382 %
  (predicted -0.0287 %), ratio 0.70.
  The designed metric is limited by noise, the weak point stated in the design. On the lattice emit_y of
  the large arms rises in the first turns (g at turn 100: +0.13 % at s 10, +0.30 % at s 20) and then
  oscillates with a period of 5 turns, rms about a line 2.8e-4 and 3.7e-4, against a signal of 2.9e-4
  and 6.2e-4; a difference of two single turns carries about 1.4 times that rms. On the map the rms is
  0.9e-4 (map G_10 is 1.33 times its prediction for that reason).
  Outside the design (line fit over turns 500 to 3999, times 3499): map -0.0266 % and -0.0564 % (0.93 of
  the prediction at s 10 and 20); lattice -0.0371 % and -0.0518 % (1.28 and 0.83 of its prediction).
  The lattice slope has the sign and the order of the map term; it does not scale with emit_x as the
  term does (s 20 over s 10: 1.40 against 2.13), so another amplitude-dependent evolution of emit_y of
  the order 1e-4 is present on the lattice. No verdict from LQ47b.
  KNOWN_ISSUES 48 in the s 20 lattice arm: its 5 lost particles are counted again on 630 turns of the
  window (emit_x spikes at the start of each chunk); with those turns masked the fit gives -0.0526 %
  (-0.0518 % unmasked).
- LQ47c (design, before the runs; a new specification after LQ47b, for the reason above). The lattice
  with the radiation of the Quadrupole elements off (radiation_flag 0 on the 2787 Quadrupole elements;
  all of S_x 182.38 and S_y 132.00 sits in them, checked with `quad_sums` by element type; with the flag
  off the 6d twiss gives the same energy loss per turn and damping rates within 4e-5 in x and y and
  9e-4 in z). Arms s = 1, 10, 20, otherwise as the lattice arms of LQ47b (seed 1, 2e4 macroparticles,
  4000 turns, mean radiation, no wake, htc). Driver `lq47/noquadrad.py` (untracked in the worktree).
  Quantity: D_s = g_s (LQ47b lattice, quadrupole radiation on) - g_s (off). The first-turn rise and the
  5-turn oscillation are expected in both and cancel in D_s if they do not come from the radiation.
  Metric (a line fit, since LQ47b showed the two-turn difference too noisy): slope of D_s over turns 500
  to 3999 times 3499. Prediction P_s: the issue 47 formula with the emittances of the on arms (P_20
  -0.062 %, P_10 -0.029 %).
  Validity: loss at most 0.1 % in each arm; rms of D_20 about its line below 20 % of |P_20| (1.2e-4), else
  no verdict. Turns where n_alive exceeds its running minimum (KNOWN_ISSUES 48) are left out of the fit.
  Reading at s 20: D / P within 0.8 to 1.2: the lattice carries the term at the size the map gives it;
  below 0.5: the map term overstates; else partial. Reported: the same at s 10, the slope of g_s with the
  quadrupole radiation off (the amplitude-dependent evolution that is not the term), the two-turn metric.
  Limit, as before: both models use the xtrack radiation (photon along the motion); a yes says the map
  term is the lattice's, the physics itself rests on the derivation and the literature.
  Submitted 2026-12-30 (fcf2ff1 with the untracked driver; htc, limit 12 h for 6 h measured): s 1, 10, 20:
  1026767 to 1026769. Checked at the reading: each run ended in its first job (a resubmitted job would
  resume without the driver) and its log carries "radiation off in 2787 Quadrupole elements".
- V3 result (2026-12-30; 22 runs COMPLETED, 998829 to 998850, with 927024 and 927025 for 1e11 at 15245
  turns; `mech/vfp_v3.py`, vfp_v3.log, s3_vfp_v3_20261230.png). Window mean of sigma_delta over turns
  30000 to 61000 [1e-4], populations 1, 2, 3, 5, 7, 10 e10 (natural 1.649, natural + 5 % 1.732):
  T0.4, 15245 turns: 2.57 4.92 4.77 8.22 8.20 8.23. T0.2, 15245 turns: nan 2.66 5.72 5.71 7.59 8.96.
  T0.4, 3811 turns: 1.99 2.35 5.79 6.66 7.22 7.84. T0.2, 3811 turns: nan 2.22 5.73 6.21 7.20 7.30.
  As written: threshold 1e10 at both damping times for T0.4, 2e10 at both for T0.2 (1e10 has no reading),
  ratio 1.00: strong.
  The reading is not retained. Three defects, the first two of the design:
  (a) the threshold falls on the lowest population with a reading, so the scan does not bracket it; equal
  thresholds then say nothing about the damping time;
  (b) at 15245 turns the window is not relaxed: the no-wake run from the same start (v0i_nowake) has a
  window mean of 1.796e-4, +8.9 % of natural, above the 5 % limit without any wake;
  (c) the solver is not clean at low population: density down to -3.4 % (T0.4) and -4.3 % (T0.2) of the
  peak at 1e10, sigma_delta oscillating down to 3.8e-5 (T0.4) and below 1e-5 (T0.2), under the natural
  value, and not finite on 1630 and 3649 turns of the window for T0.2 (negative variance). The grid checks
  (V0 iv, V2g) are at 1e11 only. At 1e10 the excess over natural (+21 % at 3811 turns) is of the size of
  these oscillations: grid artefact not excluded.
  Reported, outside the design (no verdict from it): (1) in three of the four cases the window mean steps
  between 2e10 and 3e10 (T0.2: 2.66 to 5.72 and 2.22 to 5.73; T0.4 at 3811 turns: 2.35 to 5.79), at the same
  place for a damping time 4 times shorter; T0.4 at 15245 turns is at 4.92 already at 2e10 (burst from turn
  32000). Consistent with a threshold between 2e10 and 3e10 that does not move with the damping time, on a
  scan whose steps are a factor 1.5. (2) T0.2 over T0.4 at 4 kicks, window means, 2e10 to 1e11: 0.94 to
  1.00 at 3811 turns, 0.54 to 1.20 at 15245 turns: no step between the tables at any population. (3)
  Spectrum of the line-density perturbation around the onset: peak at 11 to 43 GHz (wavelength 7 to 27 mm,
  the bunch scale), falling by 3 decades at 300 GHz; no band near the smoothing length (750 to 1500 GHz)
  grows. The onset rule (1.2 times the minimum of the 500-turn mean) was chosen after seeing the curves.
  Open: whether the solver holds at 1e10 to 2e10 (halved grid there), and a scan that brackets the
  threshold with a relaxed window. Design to write before any run.
- KNOWN_ISSUES 48, cause and extent (2026-12-30; read in xtrack 0.98.12 `particles_monitor.h` and shown on
  a toy line, `i48/toy.py`: drift and aperture, 6 particles, chunks of 10 turns, one monitor reused). The
  monitor writes a row only for a particle that is tracked; a lost particle is skipped. Its rows keep the
  previous chunk, state above zero. Toy: losses at turns 2, 4, 14, 25; n_alive of every chunk reads
  6 6 6 5 5 4 4 4 4 4. The extent is wider than first written: a particle lost in the first chunk comes
  back at the in-chunk turns before its loss (LQ47), and a particle lost in a later chunk is counted at
  every turn of every later chunk, with coordinates frozen one or two chunks before. n_alive then never
  shows a loss after the first chunk; the "Survival" line of the log is Rank 0 only.
  Consequence for the analysis mask (turns where n_alive exceeds its running minimum): it covers the
  first-chunk losses only. LQ47b: Rank 0 survival 5000/5000, 5000/5000, 4998/5000 (logs of 1015930 to
  1015932): no sign of later losses on a quarter of the bunch; not shown for the three other quarters.
  Fix (approved 2026-12-30): the state rows of the reused monitor are set to zero before each chunk; the
  "Survival" line counts all ranks.
  Benchmark B48 (criteria before the runs; CC flash, fixed code in a new worktree, driver `a120/loss.py`
  = the LQ47 driver plus the particles of all ranks written after the tracking). Lattice, s 240 (120 nm),
  matched, no wake, GAUSSIAN_NOISE=0, 20000 macroparticles, 300 turns, seed 1 (LQ47 lost 45 % in 20 turns
  and went on losing):
  L100 fixed code, chunk 100; L50 fixed code, chunk 50; U100 unfixed code (fcf2ff1), chunk 100; M fixed
  code, map, s 1, 4000 turns (the configuration of 1015933, no loss).
  Pass, all four: (P1) n_alive of L100 never increases; (P2) n_alive of L100 equals, at every turn t,
  20000 minus the number of particles of the written set with state at or below 0 and at_turn below t
  (second instrument: the particle object, not the monitor; convention checked on the toy); (P3) L100 and
  L50 agree at every turn: n_alive equal, emit_x, emit_y, sigma_z, sigma_e, mean_x within 1e-12
  relative; (P4) M has every bunch dataset bit-identical to 1015933. Control: U100 must fail P1 or P2
  (else the benchmark does not see the defect: void). Reported: number of losses per chunk, the
  all-rank survival line against n_alive of the last turn.
  Known before the runs: the phase-space samples of a particle lost in an earlier chunk still hold its old
  coordinates (the sample carries no state); not changed by this fix.
  Fix cef4436. Submitted 2026-12-30 (CC flash; fixed code in the worktree xsuite_heb.v23-i48 at cef4436,
  U100 from xsuite_heb.v23-t46 at fcf2ff1; untracked driver): L100 1030157, L50 1030158, U100 1030159,
  M 1030160.
  B48 result (2026-12-30; `a120/b48.py`, `b48.log`, figure `s3_b48_20261230.png`). L100, U100, M
  COMPLETED; L50 stopped itself at turn 250 of 300 (exit 2, "interrupted"): the run leaves a margin of
  30 min before the job limit (1800 s, capped at half the limit), so on the 1 h flash queue a run stops at
  the first chunk end after 30 min. All 9163 losses fall before turn 84 (state -1, the 1 m limit).
  (P1) L100: n_alive never increases: pass. (P2) L100: n_alive equals the count from the particle object
  at 300 of 300 turns: pass. (P3) L100 against L50: the six quantities are equal to the last digit over the
  250 common turns (L50 has 6 of its losses in its second chunk); turns 250 to 299 not covered: pass on 250
  turns, not complete as written. (P4) M against 1015933: the 16 bunch datasets are identical: pass.
  Control: U100 fails P1 (n_alive jumps back to 20000 at turns 100 and 200) and P2 (168 of 300 turns, up
  to 9163 lost particles counted): the benchmark sees the defect. Survival line of the fixed code
  10837/20000 = n_alive of the last turn; the unfixed line reads 2690/5000 (Rank 0).
  L50 rerun for the 50 missing turns: same run on htc with a 2 h limit, 1031746 (L50b). The tag waits
  for it.
  L50b (COMPLETED, 300 turns, cef4436, chunk 50; losses per chunk 9157, 6, 0, 0, 0, 0): P1 and P2 hold on
  it; (P3) the 16 bunch datasets are identical to L100 at all 300 turns: pass. B48 passes as written, all
  four criteria and the control. Tag v23.9.10. Open: list of the stored runs with losses; samples and
  per-particle tunes of lost particles (below).
- A120, the loss of a 120 nm beam on the lattice (design, before the runs; approved 2026-12-30).
  Known: the lattice has no aperture element (heb_ring_z_v261.json: Drift, Bend, Multipole, Quadrupole,
  Sextupole, Marker, Replica, Cavity) and the run code adds none; xtrack stops a particle at |x| or |y|
  above 1 m (state 0), on a longitudinal cut (-2) or when it has radiated all its energy (-10). A loss is
  therefore a particle that diverged, not one that touched a chamber.
  Question: which particles are lost, by which mechanism, and from which start emittance.
  Rivals: (h1) transverse dynamic aperture of the lattice at Q' 0: loss set by the start action J_x, with
  a boundary that does not depend on the arm, state 0, within a few turns; (h2) longitudinal: large J_x
  lengthens the path and adds radiation in the quadrupoles, the particle leaves the bucket: loss after a
  fraction of the synchrotron period (30 turns), delta of percent size before the loss, dependence on
  the start delta and zeta; (h3) radiation: state -10; (h4) the start: loss in the first turn at any
  action (draw or matching defect).
  Runs (CC flash, fixed code, driver `a120/loss.py`, as B48: lattice, matched, no wake, GAUSSIAN_NOISE=0,
  20000 macroparticles, seed 1): s = 20, 40, 60, 120 (10, 20, 30, 60 nm), 100 turns; s = 240 is L100 of
  B48 (300 turns).
  Quantities: per arm, lost fraction at turn 100; state codes; turn of loss; x, y, delta at the loss;
  start J_x, J_y (4d twiss at the line start, computed locally from the same lattice), start delta and
  zeta of lost against kept particles. J50 = the start J_x at which half of the particles are lost by
  turn 100 (bins of J_x with at least 100 particles).
  Readings: h1 if state 0 for more than 95 % of the losses and J50 agrees between the arms that have
  one within 20 %, with the lost fraction above 2 J50 over 90 %; h2 if the lost fraction at fixed J_x
  changes by more than a factor 2 between the lower and upper halves of |delta| or the median loss turn
  is above 15; h3 if state -10 exceeds 5 % of the losses; h4 if more than 5 % of the losses are in turn 0
  or 1 at J_x below J50 / 2. Mixed otherwise, reported as such.
  Reported: the start emittance at which the lost fraction passes 0.1 % (interpolated on the scan);
  the place of the map runs of study 3 (117 to 120 nm saturated state) and of the LQ47 arms on it.
  Second step, design after the reading: an independent measure of the boundary (single particles on a
  grid of start amplitudes, on and off momentum) and the fix. If h1 holds the map lacks the limit: the fix
  would be a validity bound or a cut on the map, to be proposed with its benchmark.
  Limits: one seed, mean radiation only, 100 turns (300 at 120 nm), ideal lattice without errors, Q' 0.
  Submitted 2026-12-30 (CC flash, cef4436 with the untracked driver): s 20, 40, 60, 120: 1030161 to
  1030164.
  A120 result (2026-12-30; five runs COMPLETED; `a120/a120.py`, `a120.log`, `tw0.json`, figure
  `s3_a120_20261230.png`). Correction to the design: the 1 m limit sets state -1, not 0 (xtrack
  `local_particle_custom_api.h`); state 0 needs an aperture element, and there is none. Read with -1.
  Lost at turn 100, of 20000: 10 nm 5 (0.025 %), 20 nm 271 (1.36 %), 30 nm 1032 (5.16 %), 60 nm 4348
  (21.7 %), 120 nm 9163 (45.8 %). All losses state -1; 89 to 92 % beyond 1 m in x, the others in y; median
  turn of loss 3 to 4; all stopped in drifts, in every quarter of the ring (arms of 20 nm and above).
  J50 (start J_x with half lost): 91.2, 94.2, 90.1, 90.2 nm at 20, 30, 60, 120 nm (none at 10 nm): agree
  within 5 %. Lost fraction above 2 J50: 100, 94, 98.5, 99 %. The lost fraction against J_x is the same
  step in all arms, from 0 below about 60 nm to 1 above about 200 nm. A sharp boundary at 91 nm gives exp(-91 nm /
  emit_x) = 0.014, 1.2, 5.2, 22.7, 47.7 % against the measured 0.025, 1.36, 5.16, 21.7, 45.8 %.
  h2: at fixed J_x the lost fraction of the two halves of |delta| differs by a factor 1.56 at most (one
  bin of 11 at 60 nm; 1.12 to 1.16 in the other arms; medians 1.02 to 1.16), below 2; median loss turn 3
  to 4, below 15. h3: no state
  -10. h4: no loss in turn 0 or 1 below J50 / 2.
  Reading, as written (with -1 for the limit code): h1. The lattice of the run code holds no particle
  above a horizontal action of about 91 nm (amplitude 3.7 mm at the line start, beta_x 77 m), whatever its
  momentum, and loses it within a few turns.
  Reported: the lost fraction passes 0.1 % at a start emittance of 12.7 nm (log interpolation between 10
  and 20 nm; 5 losses at 10 nm). The saturated map states of study 3 (117 to 120 nm) are beyond what this
  lattice holds: it loses 46 % of such a beam in 100 turns. LQ47 arms: s 1 and 10 below the limit, s 20
  (10 nm) at 0.025 % in 100 turns.
  Not shown by A120: what sets the boundary (the lattice design, the thin slicing of the run code, the
  radiation); whether an instrument other than the run code finds it. Second step: A120b below.
- Issue 47 and A120, literature read in the source (2026-12-30).
  (1) Bogomyagkov, Levichev, Sinyatkin, Glukhov, arXiv:1811.04554 (pages 1 to 8 read). Radiated power,
  their eq. (3): proportional to K0^2 (1 + 2 p_sigma) + 2 K0 K1 x + K1^2 (x^2 + y^2). Energy lost per turn
  in the quadrupoles, eq. (1): U_q = E0 Gamma Pi [<K1^2 beta_x> J_x + <K1^2 beta_y> J_y], with Gamma =
  C_gamma E0^4 / (2 pi p0 c). Equations of motion (5) and (7): the friction on p_x and on p_y carries
  the same bracket, so the term K1^2 (x^2 + y^2) damps each plane in proportion to the amplitudes of
  both planes. This is the cross-plane term of issue 47. The authors note these terms, call their
  influence small in their case (FCC-ee Z, vertical dynamic aperture) and drop them.
  Check against our formula: Gamma at 20 GeV = 8.846e-5 m/GeV^3 x 8000 GeV^3 / (2 pi) = 0.1126 m; ours,
  K / E0 = 20.54 / 182.38 = 0.1126 m. Same coefficient. With <x^2> = beta_x emit_x, the friction of (7)
  on p_y gives a relative damping of emit_y of Gamma S_x emit_x per turn, the cross term of the formula.
  Reading: the extra damping of one plane by the emittance of the other is in the published equations
  of motion for radiation in quadrupoles (classical power proportional to B^2, loss along the
  momentum). It is physical in that sense; no paper read here measures or isolates it. Size at 20 GeV:
  2.5e-6 per turn at 120 nm against 6.6e-5 per turn of natural damping (3.8 %); 1e-8 per turn at the
  start emittance.
  Same paper, for A120: with radiation in the quadrupoles the tracked dynamic aperture of the FCC-ee Z
  lattice falls from 142 to 57 sigma_y and from 109 to 65 sigma_x (section II). Horizontal loss: shift
  of the synchronous point and synchrotron oscillation from the extra loss (table III), tune driven to
  the integer by detuning with amplitude and its chromaticity (table IV), loss in under 100 turns
  (figs. 5, 6). Vertical loss: parametric resonance from the energy modulation at twice the betatron
  frequency, boundary J_y,lim = 2 |B1| / |B2|, eq. (54). Both are rival h2 of A120 in a sharper form:
  the loss needs the radiation in the quadrupoles. A120 as designed does not switch it off; the second
  step can (the LQ47c driver).
  (2) Barbarin, Iselin, Jowett, Particle Dynamics in LEP at Very High Energy, EPAC 1994, p. 193 to 195
  (read in full). Tracking in MAD with the energy loss taken from the field each particle sees. "Extra
  radiation loss in quadrupoles due to large transverse amplitudes drives the particle unstable in
  synchrotron phase space" (radiative beta-synchrotron coupling), a hard limit on the dynamic aperture
  seen only with damping (fig. 1: y = 6 mm lost in a few turns at 90 GeV). No formula for the transverse
  damping. Its ref. 4 (Jowett, 4th Workshop on LEP Performance, CERN SL/94-06, 1994, p. 47) is the full
  account: not read.
  (3) Jowett et al., EPAC 1996, p. 905 (read on JACoW 2026-12-31, see the entry of that date; the file at
  https://jowett.web.cern.ch/papers/epac96/dynpost1.pdf): behind
  the CERN login, not read; title and content not confirmed.
- KNOWN_ISSUES 48, what is left after the fix (checked 2026-12-30 on B48 L100, 1030157; question of
  Adnan Ghribi: would NaN in the samples do more harm?).
  Phase-space samples (Rank 0, first 200 turns, 5000 particles): the 2310 lost particles of Rank 0 read
  exactly 0 in all coordinates from their loss to the end of the first chunk (turn 99: 2310 zeros, all
  lost), then repeat the first chunk in the second (turn 150 equals turn 50 for every lost particle,
  for no kept one). The samples also hold the diverging turns before the loss (largest |x| 0.123 m).
  Per-particle tunes (NAFF, COMPUTE_TUNES=1): computed from the same monitor rows without the state, so
  a lost particle gets a tune from zeros or repeated rows (read in the code, not run).
  Readers of the samples in the repository: `analysis_ramp.ipynb` only (min, max, max of |.| for the
  axis limits, scatter). With NaN: HDF5 float32 and scatter accept it; `np.max(np.abs(.))` returns NaN and
  `set_xlim` then raises ValueError (checked), min and max print NaN. Three lines to change to the
  NaN-aware functions.
  Proposal (not applied, waits for approval): NaN in the samples and in the per-particle tunes where the
  monitor state is not above 0; NaN-aware limits in the notebook. A NaN fails loudly in one known
  place; the present zeros and repeats plot as beam.
- Timeout margin on short queues (explained 2026-12-30). `ExperimentManager` stops the run at the first
  chunk end with less than DEFAULT_TIMEOUT_MARGIN = 1800 s left before the job limit, capped at half the
  limit. The 1800 s were sized for chunks of about 15 min, so that a chunk started before the margin
  ends before the limit. On the 1 h flash queue the margin is 30 min, whatever the chunk time (B48 L50:
  274 s per chunk). Proposal (not applied): margin from the measured time of the longest chunk so far
  (twice that, plus the write), with a floor.
- T46 result (2026-12-31; six runs COMPLETED in their first job, 999068 to 999073, 28 to 35 h;
  `e47/t46.py`, t46.log, s3_t46_20261231.png). As written: issue 46 confirmed in tracking.
  Control met: arm C (same cuts, one kick) over the one-kick runs without cuts: T0.2 1.0029, T0.4 1.0187
  (within 3 %): the segmentation alone does not move the state.
  Metric, sigma_delta over turns 30000 to 61000 [1e-3]: S (10 kicks) T0.2 0.7231 and 0.7139 (seeds 1, 2),
  T0.4 0.8449 and 0.8136; C T0.2 1.5229, T0.4 0.7436. Ratio T0.2 / T0.4 of arm S: 0.856 and 0.878 per
  seed, 0.867 on the seed means; arm C 2.048; one kick without cuts 2.080. Below 1.2: the step from 0.4
  to 0.2 mm is a property of the one-kick map in tracking too.
  Reported: with the split wake both tables burst (sawtooth, sigma_delta between 0.49 and 0.94e-3 at
  T0.2, 0.50 and 1.21e-3 at T0.4, period about 7500 to 11000 turns); the steady 1.52e-3 state of T0.2 is
  gone, as in the solver. Against the solver at 4 and 16 kicks (0.82 to 0.86 and 0.89 to 0.90e-3): T0.4
  inside (0.83), T0.2 12 to 20 % below (0.72). f_out_window 0 and no loss in all six. Blocks of 5000
  turns scatter between 0.62 and 0.79 (T0.2) and 0.64 and 1.06 (T0.4): the window mean of a bursting
  state depends on the phase of the bursts; the two seeds differ by 1.3 % (T0.2) and 3.8 % (T0.4).
  Not shown: the transverse columns with a split wake (longitudinal only here); convergence in the
  number of kicks in tracking (10 only; the solver gave 4 against 16 within 5 %); why the T0.2 mean sits
  below the solver; the RF was left lumped at the cavities.
  Next (to propose, user decision): the fix of KNOWN_ISSUES 46, the wake applied at several points of
  the ring with every column, which needs the optics and the frame of each kick point.
- KNOWN_ISSUES 46, design of the fix (2026-12-31; written before any code or run; waits for the user's
  approval).
  Problem. The wake of the whole ring is applied in one kick per turn. A density ripple of wavelength l
  is phase mixed between two kicks by 2 pi * 0.84 mm * (sigma_delta / 1e-3) / (n l) rad rms, n the
  number of kicks per turn (alpha_p C = 0.837 m). With n 1 this is 5.3 rad at 300 GHz: the map lets the
  bunch see a ripple the ring would have mixed. Solver (V2) and tracking (T46) both lose the 0.4 to
  0.2 mm step when the wake acts in several kicks.
  Analysis before the runs.
  (a) Kicks. n points at s_k = k C / n from the line start (the first element at or after s_k; k = n is
  the line end, the kick point of today). Weight w_k = length since the previous point / C; sum 1 by
  construction. n 8 gives the points ip_2 to ip_8 and the line end, the cuts of T46.
  (b) Longitudinal. Kick k carries w_k of the longitudinal column. Total loss unchanged to first order
  in the slip between the kicks.
  (c) Transverse. The dipolar columns are weighted to <beta> (KNOWN_ISSUES 12); kick k at local beta_k
  carries w_k <beta> / beta_k per plane. First-order coherent tune shift: sum_k beta_k w_k <beta> /
  beta_k = <beta>, the value of one kick. On the map each kick sits in its own ChromaticFrame pair
  with the lattice optics in delta of its point (KNOWN_ISSUES 36): `segment_chromaticity` already holds
  beta and alpha against delta at every cut and keeps the line end only. On the lattice no frame.
  (d) Phase mixing left per kick interval at 300 GHz (the band the 0.2 mm table adds) and 1e-3: 0.66 rad
  at n 8, 0.33 at 16, 0.16 at 32; at 600 GHz (0.1 mm table) twice that. "Small against 1" is not a
  rule: the number of kicks is shown converged in tracking (B46.4). Solver reference: n_s 16 against 4,
  sigma_delta +4.1 % (T0.4) and -0.6 % (T0.2), ratio T0.2 / T0.4 1.039 against 1.088.
  (e) What is spread. The total table, every component by length. Checked on the component files
  2026-12-31 (rf_scaling.model, peak of |W|): the resistive wall is 98.2 % (0.4 mm) and 99.2 % (0.2 mm)
  of the longitudinal peak, the RF cavities 2.6 % and 0.7 %, bellows 4.3 % and 1.2 %, BPM below 1 %; in
  dipole_x the RF is 32 % and 19 % of the peak. The RF cavities sit in one straight, so their wake is
  one kick per turn in the machine: spreading it misplaces at most 2.6 % of the longitudinal peak, and
  in the transverse planes keeps the first-order tune shift (c). Alternative not taken: RF component
  at the cavities, the rest spread (needs a component table per run in place of one total table).
  (f) Not changed: RF at the cavities (T46 reproduced the solver with it lumped), IBS kick point,
  damper (one device), wake window and slices, equilibrium start (it uses the summed table).
  (g) Stated consequence: kick points inside the arcs have dispersion, so the longitudinal kick there
  moves the betatron coordinate by -D delta_kick. This is the machine's own coupling (the wall is in
  the arcs); with one kick at the line end it was taken at one point. emit_x is reported for it.
  Code (final shape, one option). `--wake_kicks n` (`WAKE_KICKS`), map and lattice, every column;
  `--wake_split` is removed (T46 stays reproducible at fcf2ff1). Map: the n - 1 interior points become
  map cuts beside the existing ones (line start, IBS kick point, cavities, MAP_CUTS); the wake kicks
  at the n points only. Lattice: the wake elements are inserted at the same elements. Recorded in the
  run inputs: n, the element name, s, beta_x, beta_y, D_x and weight of each kick. Default 1 until
  B46.4 is read; the default after it is a user decision (it changes every result with wake).
  Benchmarks, criteria before the runs.
  B46.1 Linearity (test in tests/, seconds, no cluster). n wake elements of weights w_k at one place
  against one element of the full table, one bunch, all columns: kicks equal within 1e-12 relative.
  B46.2 Identity. `--wake_kicks 1` against the commit before: 16 of 16 bunch datasets bit for bit, map
  (1e5, 300 turns) and lattice (2e4, 100 turns), both on the flash node (one node group).
  B46.3 Transverse, first order. The step 6 set (`submit_wake_beta_bench.sh`: N 0, 1e9, 2.5e9, 5e9,
  1e10, 3 seeds, beta_eff = -dQ / dX per plane), three arms at the new commit: map n 1, map n 16,
  lattice n 16. Pass: beta_eff of map n 16 against map n 1, and of lattice n 16 against map n 16,
  within the seed limit or 2 % in both planes (the criterion of step 6).
  B46.4 Convergence in n. Map, 1e11, full table, equilibrium start, 1e6, window 10 sigma_z, 61000
  turns; T0.4 and T0.2; n 8, 16, 32; seeds 1, 2, 3 (18 runs). Metric: sigma_delta over turns 30000 to
  61000 (decision of 2026-12-28), seed mean; seed spread = (max - min) / mean over the 3 seeds.
  Control: at n 32, the same cuts with one kick (seed 1, both tables) within 3 % of the one-kick runs
  without cuts (1.5185e-3, 0.7300e-3), as T46 (found there: 0.3 and 1.9 %); else the cuts move the
  state and the scan is void.
  Converged at n: |sigma_delta(n) / sigma_delta(32) - 1| not above the larger seed spread of the two,
  on both tables. Adopted n: the smallest converged one. If 16 does not agree with 32: not converged,
  n 64 is designed next and nothing is adopted. Fix effective: ratio T0.2 / T0.4 at the adopted n
  below 1.2 (the reading of T46). Stated resolution: a bursting state, so the seed spread is a few
  percent (T46: 1.3 and 3.8 % between two seeds); a change smaller than that is not seen.
  Reported, no criterion: T0.1 at n 16 and 32 (seeds 1, 2); n 8 with the longitudinal column only,
  seeds 1 and 2, against T46 arm S; emit_x, emit_y, burst range and period, f_out_window, losses,
  5000-turn blocks, time per turn against n.
  Sizing. Smoke on flash first (1e5, 300 turns, n 8, 16, 32, all columns): time per turn, weights,
  beta_k and D_k printed. T46 took 28 to 35 h at 10 longitudinal kicks; the limits of B46.4 come from
  the smoke (htc, 7 days at most). Ramp: a 300-turn map ramp smoke at n 16 (runs, cuts and frames
  built along the cycle).
  Steps, each with the user's approval: 1 code, B46.1, B46.2, smokes; 2 B46.3; 3 B46.4; 4 default,
  KNOWN_ISSUES 46 with the list of affected runs, tag. No tag before B46.3 and B46.4 pass as written.
  Limits. One intensity (1e11) and one optics in the scan; the lattice is not run to the late state
  (5 to 10 s per turn at 2e4), so the lattice arm is checked at first order only (B46.3); the 12 to
  20 % of T0.2 below the solver is not addressed by the fix (the solver grid check V2g differs by 17 %
  itself); the RF share in (e).
- KNOWN_ISSUES 46, questions of the user on the design figure and decision (2026-12-31).
  Correction of wording in (e): the percentages are the peak of |W| of each component over the peak of
  |W| of the total. The peaks sit at different s, so they do not add to 100 %.
  Q1, why the longitudinal wake at 0.2 mm is so much higher than at 0.4 mm (`d46/d46b_fig.py`,
  s3_d46b.png; component files, no run). The reference wall is NEG 150 nm on copper. Negative peak of
  the resistive-wall wake potential at 0.4, 0.2, 0.1 mm [kV/pC]: Cu 13.8, 39.6, 117.0 (exponents in
  1 / sigma 1.52, 1.56); NEG 50 nm 17.4, 55.8, 200.8 (1.69, 1.85); NEG 150 nm 25.5, 95.0, 390.9 (1.90,
  2.04); NEG 300 nm 38.4, 158.5, 615.0 (2.04, 1.96). So 0.4 to 0.2 mm is x3.73 on the reference wall
  (x4.32 on the positive peak), x2.88 on bare copper. Reading: bare copper follows sigma^-3/2, the law
  of the resistive-wall wake potential of a Gaussian bunch (A. Chao 1993 ch. 2, eq. 2.16 and 2.194,
  read 2026-12-31: point wake and loss; the Cu files give 1.52). The coating adds a term of exponent 2 and
  bipolar shape, as an inductive wake (proportional to the slope of the line density, peak as
  1 / sigma^2): the wake grows with the coating thickness and turns bipolar (min / max at 0.4 mm: Cu
  -13.8 / +6.3, NEG 300 nm -38.4 / +29.5), while the loss factor at 0.4 mm moves little (Cu 6345, NEG 50
  6401, NEG 150 6633, NEG 300 7454 V/pC). Not explained: at 0.2 to 0.1 mm the positive peak and the
  loss factor of the coated walls grow faster than sigma^-2 (NEG 150: x7.28 and x5.92).
  Q2, why the total at 0.4 mm is below the resistive wall. On the positive lobe the three geometric
  components have the opposite sign (negative is an energy loss in the table convention, KNOWN_ISSUES
  11). At s +0.50 mm: wall +16846.5, RF -482.5, BPM -152.5, bellows -1113.2, total +15098.4 V/pC. On
  the negative peak (s -0.31 mm) they add: wall -25473.8, total -25934.2. The sum of the four
  components equals the upstream total file within 0.02 V/pC.
  Decision of the user: "Ok for both". Read as: step 1 approved, and the RF component at the
  cavities with the rest spread (the alternative of (e)); to be corrected by the user if the second
  was meant otherwise.
  Amendment of the design, replacing (e), before any code. Option `--wake_local <table>`
  (`WAKE_LOCAL`): the table of the components that are local in the machine (the RF cavities; same
  format and time grid as the wake table, written by rf_scaling from the same component files). The
  run spreads (table - local) over the n points and applies local in one kick at the exit of the
  cavity segment (an existing map cut; after the last cavity on the lattice), dipolar columns times
  <beta> / beta there, in its own frame on the map. Without the option everything is spread. Recorded
  in the run inputs: the file and its sha256. B46.1 adds: local and (table - local) at one place
  against the full table within 1e-12. B46.2 unchanged (no option, n 1). B46.3 and B46.4 run with the
  RF table; the n 8 longitudinal-only arm against T46 runs without it.
- Q1 again, the cause (user: "That does not explain why"; 2026-12-31; `d46/d46c_fig.py`, s3_d46c.png;
  component files, no run). The wake potential in V/pC is the point-charge wake w convolved with the
  line density of unit charge. Two causes, both checked on the files.
  (1) Bare copper. The wall impedance rises as sqrt(omega) (skin depth as omega^-1/2), so the point
  wake is homogeneous, w(s) as s^-3/2. With s = sigma u the convolution gives W(s; sigma) =
  sigma^-3/2 F(s / sigma) (derived here): a bunch half as long has twice the peak current per unit
  charge and reaches twice the frequency, where the wall is sqrt(2) more resistive: 2 sqrt(2) = 2.83.
  Check: the Cu files at 0.4, 0.2, 0.1 mm times (sigma / 0.4 mm)^1.5 against s / sigma fall on one
  curve (peaks 13.8, 14.0, 14.6 kV/pC; x2.88 and x2.96 per halving).
  (2) Coating. NEG is 60 times more resistive than Cu (1e-6 against 1.66e-8 Ohm m, IW2D inputs) and
  thin against its skin depth (1.6 um at 100 GHz, estimate from the resistivity). The image current
  flows in the copper and the magnetic field fills the layer: an inductance. Thin-layer limit of the
  two-layer surface impedance (derived here): Z_s = Z_Cu + j omega mu0 d (1 - rho_Cu / rho_NEG), so
  L = mu0 d C (1 - rho_Cu / rho_NEG) / (2 pi b). The wake of an inductance is L c^2 lambda'(s):
  bipolar, no net loss, peak as 1 / sigma^2 (twice the current slope from the current, twice from the
  time): x4 per halving. Check: (NEG - Cu) of the files fitted with L c^2 lambda'(s) at 0.4 mm gives
  |L| 30.5, 91.9, 184.5 nH for 50, 150, 300 nm (ratios 1 : 3.01 : 6.05) and the shape of lambda'. The
  formula with C 90644.84 m gives these L for b 29.0 to 29.2 mm; the pipe radius of the model was not
  re-read today (30 mm in the note on the budget repository: 3 % apart).
  Sum on the reference wall: at 0.4 mm the copper part and the coating part have about the same peak
  (13.8 and 12.5 kV/pC), one growing x2.83 and the other x4: x3.73 as found.
  Limit of (2): the fitted L rises as the bunch shortens (150 nm: 91.9, 101.9, 112.2 nH at 0.4, 0.2,
  0.1 mm) and at 0.2 mm the files are shifted against lambda' with a 10 % higher peak; at 300 nm and
  0.1 mm the fit fails (121 nH). The layer is no longer a pure inductance towards the 0.9 THz
  resonance of the coated wall (zspec entry of 2026-12-25). This is where the faster-than-sigma^-2
  growth from 0.2 to 0.1 mm sits; consistent with the resonance, not shown to be it.
- Q1, third reading (user: "I mean the increase from 0.4 to 0.2 for RW"; `d46/d46d_fig.py`,
  s3_d46d.png). The two tables are one wall wake seen through two test bunches (0.4 and 0.2 mm), not
  two wakes. The point wake is singular at short distance; a shorter test bunch averages it less, so
  the table peak is higher. Check: the 0.2 mm table smoothed to 0.4 mm gives the 0.4 mm table (peak
  -25475.3 against -25473.8 V/pC, 6e-5); smoothed to 1 and 4 mm both give -5200.7 and -542.0 V/pC
  (5e-6 and 7e-8). For the 4 mm beam the x3.73 does not exist: the tracking convolves the table with
  the bunch density. The tables differ only for density structure shorter than about 0.4 mm, which
  the 0.4 mm table cannot kick and the 0.2 mm table can: the subject of the smoothing study and of
  KNOWN_ISSUES 46.
- How the test-bunch length enters the wake kick in tracking (user question, 2026-12-31; read in the
  code: xwakes `wakefield_from_table.py`, `wit/component.py` ComponentFromArrays, `wake_table.py`;
  `d46/d46e_fig.py`, s3_d46e.png). It is not corrected. xwakes takes the table as the wake function:
  linear interpolation on the table times, negative times included, zero outside. The kick on a
  particle is the sum over the slices of (charge of the slice) x table(distance). So the beam gets
  point wake * Gaussian(sigma_w) * its own density: the wake of the bunch lengthened to
  sqrt(sigma_z^2 + sigma_w^2), 3.943 mm to 3.963 mm with the 0.4 mm table (+0.5 %), 3.948 mm with
  0.2 mm (+0.13 %). A density ripple of frequency f is kicked by the true kick times
  exp(-(2 pi f sigma_w / c)^2 / 2): at 150 GHz 0.45, 0.82, 0.95 for 0.4, 0.2, 0.1 mm; at 300 GHz 0.04,
  0.45, 0.82. The slices (sigma_w / 5.3 wide) add their own, smaller averaging (T1: no change from
  m 5.3 to 10.5). Earlier check on the smooth bunch: Haissinski loss 6.960, 6.962, 7.005 MeV for T0.4,
  T0.2, T0.1 (A2). No deconvolution is applied anywhere; a point-charge wall wake exists upstream
  (W_rw_long_point_charge.txt, named in the header of the wall files as their source; not in this
  repo); the CST components have none.
- Decisions of the user (2026-12-31, afternoon): go for the second ring test of xtrack PR 1025, then a
  draft answer (not posted without a word); CRIANN cleanup approved; explain the unexplained; verify the
  unverified references; read the finished runs; start step 1 of the KNOWN_ISSUES 46 fix.
- xtrack PR 1025, second ring (design P2, before any run). Question: does tracking with quantum
  excitation support the placement of the PR (excitation of an element half at its entrance, half at its
  exit) against all at the entrance or all at the exit?
  Ring: ring2 of the first check (40 FODO cells, 25 GeV, one cavity per cell, Q' 0) with each bend as one
  thin kick instead of 5 slices, so that the excitation of a bend sits at one point. PR head cb6a7fe for
  the twiss, own rebuild (`rebuild.py`) for the three placements; tracking code as released.
  Step 0 (seconds): the three placements and the PR on the 8 metrics of the first check (start: sigma_x,
  sigma_zeta, sigma_pzeta, eps_x, eps_zeta; mid ring: the three sigmas). Control: half and half equals
  the PR within 1e-5, table closes within 1e-8. Gate for tracking: entrance against exit differs by 1 %
  or more on at least one metric (the first check resolved 0.13 to 0.39 %). Gate missed: no tracking; the
  size is reported and a coarser ring is proposed, not run.
  Tracking (gate met): 16 seeds x 450 particles x 6000 turns, 95 % interval, Student t over the 8
  particle groups, as the first check; start from the half-and-half equilibrium.
  Reading, per metric where entrance and exit differ by more than the interval half width: a placement
  is excluded when 0 is outside the interval of tracking / placement - 1. The PR placement stands if it
  is excluded on no such metric and each of the two others is excluded on at least one. Any other
  outcome is reported as it is, no verdict.
  Limits: one ring, one energy, flat (no vertical excitation), thin single-kick bends far from the
  sliced thick elements of our lattices; the tracking places its photon kicks its own way in a thin
  element, which is part of what is tested.
- The unexplained, designs (2026-12-31, before any run; user: "Explain the unexplained").
  E0 Inventory: every "not explained" or "unexplained" mark of this plan and of KNOWN_ISSUES is listed
  with its state (explained later, with the pointer; superseded; open) and, for the open ones, the
  rival explanations and the cheapest test that separates them. No run. The open ones get a design each.
  E1 Coated wall, 0.2 to 0.1 mm (positive peak x7.28, loss factor x5.92 on NEG 150 nm, above the x4 of
  an inductance). Rivals: (h1) the coating is no longer thin for the 0.1 mm bunch: the exact two-layer
  surface impedance departs from copper plus a constant inductance; (h2) the wall model of the budget
  has more than two layers or a frequency-dependent conductivity; (h3) a table artefact (grid of the
  0.1 mm file). Test (laptop, seconds): longitudinal impedance of a round pipe from the exact two-layer
  surface impedance, radius, resistivities and thicknesses read from the budget inputs (not from
  memory), wake potential for Gaussian bunches of 0.4, 0.2, 0.1 mm, against the four wall files (Cu,
  NEG 50, 150, 300 nm). h1 holds if the negative peak, the positive peak and the loss factor agree
  with the files within 5 % for the four walls and three lengths, the x7.28 included. If only the
  0.1 mm values miss: h3 examined on the file grid. Else h2: the budget inputs are read for the model.
  E2 CC node groups (lattice runs repeat within a group of nodes and differ across groups at rounding
  level, C47c). Rivals: (g1) the processor: instruction-set dispatch in numpy or the C library; (g2)
  the compiled tracking kernel (built or selected per node); (g3) the software image or library
  versions differ between nodes. Test: one probe job of minutes per hardware group seen by Slurm, same
  image as the runs; it records the processor model and flags, the numpy dispatch and library versions,
  the sha256 of sin, cos, exp, log, sqrt on a fixed array of 1e6 doubles, and the sha256 of the
  particles after 10 turns of the LQ47b lattice at 100 particles, mean radiation, no collective
  element. g1 holds if the processor differs between the C47c groups and the function hashes split the
  same way; g2 if the function hashes agree and the tracking hash splits; g3 if versions differ. Named
  in the result: which function splits. The fix follows the cause (stated then, not now).
  E3 T0.2 mean with the wake over 10 kicks (0.72e-3) below the solver (0.82 to 0.90e-3). Rivals: (s1)
  the solver grid (V2g: 17 % at 1e11); (s2) macroparticle noise seeding the bursts in tracking; (s3)
  the window mean of a bursting state (burst phase); (s4) the RF lumped in tracking against the solver
  form. The option of T46 is removed by the fix, so the test rides on B46.4 once step 3 is approved:
  T0.2 at n 16 with 2.5e5 and 4e6 macroparticles (s2), the mean over three windows of 10000 turns (s3),
  the solver at n_s 16 on the halved grid (s1). No run before step 3.
  E4 emit_y on the lattice (LQ47b): rise in the first turns (+0.13 % at s 10, +0.30 % at s 20 by turn
  100), then a 5-turn oscillation. Rivals: (y1) the start is matched to the linear optics of the map
  frame and the lattice filaments it (amplitude detuning, chromatic terms, Q' 2 stored); (y2)
  dispersion or coupling terms missing in the matching; (y3) radiation in the quadrupoles at large
  amplitude (issue 47). Test (CC flash, 4 short lattice runs, 2e4, 300 turns, s 20): radiation off;
  radiation on with quadrupole radiation off; Q' matched to 0; start rms halved (rise as amplitude
  squared for y1). Reading: the arm that removes the rise names the cause; the 5-turn period is checked
  against the fractional vertical tune (period 1 / |2 q_y - k|). Submitted after the inventory, with
  the LQ47d design, since both use the LQ47 drivers.
- V3b step 1, reading (2026-12-31; five of six runs, 1030166 to 1030170; 1030171, T0.2 at 3e10, still
  running; `mech/vfp_v3b.py`, vfp_v3b.log, s3_vfp_v3b.png). Window mean of sigma_delta over
  natural - 1, halved grid against base grid: T0.4 1e10 +0.01 % against +20.6 %; T0.4 2e10 +177.6 %
  against +42.8 %; T0.4 3e10 +240.0 % against +251.3 % (halved over base 0.968); T0.2 1e10 +0.01 %
  against a base mean that is not finite (3649 NaN turns; +16.4 % without them); T0.2 2e10 +6.25 %
  against +34.5 %.
  Clean: NO as written, final whatever 1030171 gives. T0.4 2e10: minimum density -1.3 % of the peak
  (limit -1 %). T0.2 2e10: minimum of sigma_delta in the window 0.9515 of natural (limit 0.98). The
  three other runs pass (1e10: sigma_delta 1.0001 of natural at every turn of the window, minimum
  density -9e-8 and -1e-7). Density criterion taken over the whole run (the design does not say; the
  window alone gives the same verdict). Step 2 is not designed.
  Reading as written: T0.4 1e10 grid artefact; T0.2 2e10 grid artefact; T0.4 2e10 partial (the excess
  grows on the halved grid: bursts between 1.16 and 4.3 of natural from about turn 25000, thirds of the
  window 2.99, 2.67, 2.67); T0.2 1e10 no reading as written (base mean not finite), the halved grid sits
  at natural.
  Reported: T0.4 step from 2e10 to 3e10 x1.22 on the halved grid (base x2.46); T0.2 over T0.4 on the
  halved grid 1.0000 at 1e10 and 0.383 at 2e10. Waiting for 1030171: every T0.2 quantity at 3e10.
  Not explained: the T0.4 2e10 excess rising with the finer grid; the dip of sigma_delta to 0.95 of
  natural at T0.2 2e10 with a clean density. Outside the design: on the halved grid both tables are at
  natural at 1e10, T0.4 bursts at 2e10 and T0.2 barely moves, so the base-grid V3 thresholds (1e10 and
  2e10) do not stand for T0.4. The moment arrays were extracted on CC (`mech/vfp/v3b_mom/`); the full
  files stay there. Consequence: the solver is not a clean reference below 3e10; `vfp.py` stays a
  study script.
- BM, reading (2026-12-31; CC flash, ccwslurm0314, 1050887, 1051143, 1051362, one experiment id; logs,
  run state and result in `a120/bm/`). PASS on M1 to M5 as written. M1: first job status interrupted,
  exit code 2, Slurm state FAILED (not TIMEOUT). M2: checkpoint at turn 300 (old margin: 250). M3: margin
  printed 14.9 min for a longest chunk of 446.6 s and a write of 0 s (2 x 446.6 s = 14.89 min; the print
  resolves 6 s, not the 1 s of the criterion); 9.8 min left at the stop, below margin plus one chunk
  (22.3 min). M4: elapsed 50:21 of 1 h. M5: 800 turns written, contiguous, n_alive 20000 at every turn;
  steps of sigma_z, sigma_e, emit_x, emit_y at turns 300 and 550 between 0.2 and 2.0 of the median
  turn-to-turn step.
  The chain took three jobs: the second also stopped itself (turn 550, 15.0 min left against a margin of
  15.0 min, exit 2) and the third completed (43:58). The longest chunk of each job is its first, with
  the kernel compile (447 and 451 s against 373 to 415 s after); the factor 2 on it costs one chunk per
  job here (a sixth chunk of about 390 s would have fitted in the second job). About 10 min per job go
  before tracking starts. Chunks were slower than sized for (274 s, B48 L50).
  Seen, not part of the criteria: `inputs/is_resumed` of the result file is False for a resumed run; the
  margin is tested at chunk ends only, so the first job stopped 5 min inside its margin. No tag.
- References verified in the source (2026-12-31; Crossref, INSPIRE, arXiv; PDFs read; copies in the
  scratchpad `lit/`).
  Resistive wall: A. W. Chao, Physics of Collective Beam Instabilities in High Energy Accelerators
  (Wiley, 1993), ch. 2 (archived copy of the SLAC file): eq. 2.16, field behind a point charge as
  |z|^-3/2; eq. 2.76, impedance as |omega|^1/2; eq. 2.194, energy loss of a Gaussian bunch as
  sigma_z^-3/2 with Gamma(3/4). Verified: the point wake and the loss. Not printed there: the wake
  potential of a Gaussian bunch as sigma^-3/2 F(s / sigma); it follows from the point wake by scaling
  (derived here, checked on the Cu files: exponents 1.52, 1.56).
  Coating as an inductance: M. Migliorati, E. Belli, M. Zobov, Phys. Rev. Accel. Beams 21, 041001
  (2018), doi:10.1103/PhysRevAccelBeams.21.041001, eq. 8, coating thinner than its skin depth:
  Z / C = Z0 omega / (4 pi c b) {[sgn(omega) - i] delta_2 - 2 i Delta (1 - sigma_1 / sigma_2)}, called
  "an inductive perturbation proportional to the thickness". Same form as the L derived here
  (mu0 d C (1 - rho_Cu / rho_NEG) / (2 pi b)) with Z0 / c = mu0. Not in the paper: the wake term in the
  slope of the line density (a consequence of Z in -i omega, derived here).
  E. Belli, P. Costa Pinto, G. Rumolo, A. Sapountzis, T. Sinkovits, M. Taborelli, B. Spataro, M. Zobov,
  G. Castorina, M. Migliorati, Electron cloud buildup and impedance effects on beam dynamics in the
  Future Circular e+e- Collider and experimental characterization of thin TiZrV vacuum chamber
  coatings, Phys. Rev. Accel. Beams 21, 111002 (2018), doi:10.1103/PhysRevAccelBeams.21.111002: NEG
  thickness 1000 to 50 nm against the microwave and TMCI thresholds; wake input a 0.4 mm Gaussian bunch.
  K. Oide, A Mechanism of Longitudinal Single-Bunch Instability in Storage Rings, Part. Accel. 51
  (1995) 43-52 (KEK Preprint 94-138): purely resistive wake, threshold intensity zero.
  J. M. Jowett, Y. Alexahin, F. Ruggiero, S. Tredwell, The Dynamic Aperture of LEP at High Energy,
  Proc. EPAC 1996, p. 905-907 (MOP028L): limits from radiative beta-synchrotron coupling and the
  radiation loss in quadrupoles at large amplitude; no formula. Whether the file `dynpost1.pdf` is
  this paper: [UNVERIFIED] (CERN login).
  J. M. Jowett, Dynamic aperture for LEP: physics and calculations, Proc. 4th Workshop on LEP
  Performance, CERN SL/94-06 (1994), p. 47-71: reference confirmed on INSPIRE; text not read (CERN
  login), so whether it gives the formula stays [UNVERIFIED].
  arXiv:1811.04554 is published: A. Bogomyagkov, S. Sinyatkin, S. Glukhov, E. Levichev, Phys. Rev.
  Accel. Beams 22, 021001 (2019), doi:10.1103/PhysRevAccelBeams.22.021001 (matched by title and
  authors on Crossref; the journal text was not opened).
  Still [UNVERIFIED]: the conductivity model of the IW2D run (not a literature item; E1), the loss
  factors of the impedance model against k_loss (line of issue 44).
- E0, inventory of the unexplained (2026-12-31; read only; `e0/inventory.md` in the scratchpad, copied
  to the analysis archive). 37 distinct findings: 21 open rows, 8 explained by a later entry, 8
  superseded by a fix or a redesign. Open, by what they can change: (1) T0.2 mean below the solver
  (E3); (2) solver grid, 17 % (V3b above: not clean); (3) 0.4 mm table, 1e6 runs oscillate and 2.5e5
  do not; (4) white-noise estimate 1.8 above the 0.1 mm heating; (5) 91 nm boundary, cause inside the
  lattice; (6) LQ47d excess 1.109 and 1.137; (7) 4.4-turn oscillation of emit_y (1 / 0.225, the
  fractional horizontal tune: a candidate, not checked); (8) emit_y first-turn rise (E4); (9) IBS
  lattice minus map +0.19 % at 1e11; (10) coated wall below 0.2 mm (E1); (11) which transverse term
  drives the horizontal instability; (12) tune spread at saturation near Qs; (13) CC node groups (E2);
  (14) D1 against the full wake; (15) static x offset -4.5 um on the lattice; (16) y slope below
  DELPHI mode 0; (17) map seed spread above the lattice one; (18, 19) zeta centroid on ring2 and what
  kick_as_co evaluates (upstream); (20) five marks below the resolution of their tests; (21) three
  non-physics marks. Items 3 and 4 ride on B46.4; 6, 7, 11, 12, 14, 15, 17 need stored data or seconds
  of twiss only: designs to follow, one entry each, before any reading.
- KNOWN_ISSUES 46 fix, step 1, code (9cf2785; 2026-12-31). `--wake_kicks n` (`WAKE_KICKS`) and
  `--wake_local <table>` (`WAKE_LOCAL`) in `run_simulation.py`, `submit_tmci.sh`, `submit_ramp.sh`;
  `--wake_split` removed. Kick points: `wake_kick_points` (first element at or after k C / n; the
  line end last); weights the length since the previous point over C. Map: the interior points are
  map cuts; each transverse kick sits in a ChromaticFrame pair built from the fit of its own cut
  (`segment_chromaticity` now returns the fit of every cut). Lattice: the wake elements go in before
  the element of the point; the index of the IBS kick and of the coupling noise is shifted by the
  elements inserted before it. Local table: `rf_scaling.py --rf_only` writes the RF term alone
  (`heb_wake_rf800_ref_rfonly.csv` on the grid of the tables of the ladder, `_rfonly_grw.csv` on the
  0.003 mm grid); the run refuses a local table on another time grid (the default
  `heb_wake_total.csv` is on another grid: no local table with it). Recorded: `inputs/wake_kick_points`
  (name, s, weight, local, beta_x, beta_y, dx) and the local file with its sha256 in the input record.
  Not done in step 1: `submit_wake_beta_bench.sh` (B46.3, step 2).
  B46.1 (`tests/test_wake_kicks.py`, laptop, seconds): PASS. One point: the line end, weight exactly
  1. 8, 16, 32 points: weights sum to 1. Kicks in px, py, delta of 2e4 particles, largest difference
  over the largest kick: 8 elements of weights w_k against one 3.2e-16, 32 against one 8.5e-16, local
  and the rest against the full table 4.8e-16, local and 16 elements of the rest 4.8e-16 (limit 1e-12).
  Submitted (CC flash, jobping jp-05f6a8, worktrees xsuite_heb.v23-k46 at 9cf2785 and, for the
  reference arms, xsuite_heb.v23-m49 at 56e7a0d: no code change between 56e7a0d and 1c9887c). B46.2,
  seed 1, 1e11, T0.2, window 10 sigma_z: map 1e5 x 300 turns, equilibrium start, reference 1059119,
  new with WAKE_KICKS=1 1059120; lattice 2e4 x 100 turns, matched start, reference 1059121, new
  1059122. Smokes: map n 8, 16, 32 with the RF table 1059123 to 1059125, map n 16 without it 1059126,
  ramp on the map n 16 (default table, 300 turns) 1059128. Added to the design: a lattice smoke at
  n 16 with the RF table (1059127), since the insertion in the lattice is new code and B46.2 does not
  exercise it.
- E1 result (2026-12-31; `e1/e1_wall.py`, e1_wall.log, s3_e1.png). Inputs read in
  impedance_investigations/scripts/rw_wall_variants.py (dcd0e7d): radius 30 mm, NEG 1e-6 Ohm m, Cu
  1.66e-8 Ohm m, DC, no relaxation time, no roughness, length 90644.836 m, round-pipe denominator
  1 + j k b Zs / (2 Z0) kept. Model: exact two-layer surface impedance, wake potential by direct
  integration over frequency (0.25 GHz to 12 THz). Against the files, 4 walls x 3 lengths x (negative
  peak, positive peak, loss factor): worst 0.84 %, limit 5 %. h1 holds as written; h3, h2 not needed.
  Stated: the Cu, NEG 50 and NEG 300 nm files were written with the same formula (circular); the
  independent case is NEG 150 nm (IW2D point-charge wake), within 0.8 %.
  The mechanism named in h1 is not the cause. The layer stays thin: its inductance is within 4.4 % of
  mu0 d (1 - rho_Cu / rho_NEG) up to 0.95 THz at 150 nm (10 % off at 2.6 THz; 0.67 THz at 300 nm).
  Growth 0.2 to 0.1 mm, NEG 150 nm (positive peak, loss factor, negative peak): file x7.28, x5.93,
  x4.15; exact x7.28, x5.93, x4.15; copper plus constant inductance x7.98, x6.13, x4.28; the same
  without the pipe denominator x3.75, x2.83, x3.50; copper x3.13, x3.03, x2.96. Cause: with an
  inductive wall the denominator vanishes at omega = c sqrt(2 / (b d')), d' = d (1 - rho_Cu /
  rho_NEG) (derived here, no source read): 1.76, 1.01, 0.72 THz for 50, 150, 300 nm; peak of Re Z,
  damped by the copper, at 1.34, 0.91, 0.68 THz (1.2, 2.4, 2.7 MOhm). Bunch spectrum amplitude at
  1.01 THz: 2e-16, 1.2e-4, 0.10 for 0.4, 0.2, 0.1 mm; the 0.1 mm wake rings at 0.33 mm (0.9 THz).
  The constant-inductance picture ends where the bunch spectrum reaches that resonance: between 0.2
  and 0.1 mm at 150 nm, already at 0.2 mm at 300 nm (the inductance fit that failed there). The
  0.9 THz peak noted in the mechanism entry is this resonance.
  Limits: DC conductivities (NEG near 1 THz uncertain), no roughness (`neg_cu_rough` not covered),
  three walls circular with the model. [UNVERIFIED] in a source: the resonance formula (same form
  recalled for the synchronous mode of a pipe with a thin layer, Bane and Novokhatski; not read).
- E2 result (2026-12-31; CC 1059091 to 1059097, one probe job per named node, worktree
  xsuite_heb.v23-e2 at 1c9887c; `e2/e2_probe.py`, e2_read.py, e2_read.log): g1 holds as written.
  Nodes: 0155 (EPYC 9335), 0373 (EPYC 9745), 2081 and 2064 (EPYC 9335) have AVX-512; 0360 and 0314
  (EPYC 7453) and 0086 (EPYC 7302) do not. The C47c groups are these two sets (0155, 0373 against
  0314, 0360; 0156 and 0363 not probed, same Slurm class as 0155 and 0360). numpy 2.3.5 dispatches
  on it (AVX512F to AVX512_ICL found or not). Hashes on 1e6 fixed doubles: np.exp, np.log, np.tan,
  np.arctan, power 1.5 and np.dot take two values, split exactly along AVX-512; np.sin, np.cos,
  np.sqrt, np.sum and the C library through math (sin, cos, exp, atan, log, sqrt) are identical on
  the 7 nodes. Tracking (file lattice, slicing of the run code, mean radiation, 100 particles on a
  fixed grid, 10 turns, serial context): 65 of 65 hashes identical on the 7 nodes, so g2 is out
  for the kernel alone. Versions identical (numpy 2.3.5, glibc 2.39, xtrack 0.98.12, xobjects
  0.5.12); the host kernel minor release differs but not along the split: g3 out.
  Deviations: lattice without the RF knobs of the run code; tan, arctan, power, dot, sum and the
  math hashes added; jobs placed with --nodelist. No figure (a table of hashes).
  Not shown: which numpy call of the run code carries the difference into a run (bunch
  generation, twiss, taper, matching or statistics; mean_x differs from turn 1 in C47c). The
  kernel being identical, the entry is on the Python side. Consequence until that is found: paired
  comparisons run on one processor set (AVX-512 or not), and the node is recorded with the run.
  Candidate fix, to propose, not applied: switch the AVX-512 dispatch of numpy off in the job
  environment (NPY_DISABLE_CPU_FEATURES; numpy documents the variable, its effect on these hashes is
  not tested), so that every CC node gives the bits of the second set. It changes results at rounding
  level on the first set: a KNOWN_ISSUES entry and a benchmark (the probe on both sets) come first.
  Seen in the job logs: the CC home is at 92 % of its quota.
- P2 result (2026-12-31; CRIANN debug 3557555, diagnostic 3557561; `pr1025/p2/` on CRIANN and in the
  scratchpad, pr1025_p2.png). Ring3 = ring2 with one thin kick per bend (Teapot(1); qx 8.860, qy 9.381,
  qs 0.0920, Q' 0). Control: pass (half and half against the PR 4.6e-7, limit 1e-5; table closes to
  1.4e-15). Gate: MISSED. Entrance against exit: 0.035 % at most (sigma_pzeta, eps_zeta), 0.017 % in
  eps_x, 0.0006 % in sigma_x, against the 1 % required. No tracking, as written.
  Why (diagnostic outside the design): the excitation of the bends after QF alone gives (entrance -
  exit) / half and half = -9.80 % in eps_x (-6.80 % in sigma_x^2), the bends after QD alone +9.78 %
  (+6.80 %); the two families cancel by the mirror symmetry of the FODO cell (D' jumps across a thin
  bend from -0.166 to -0.089 after QF and from +0.088 to +0.166 after QD). A symmetric ring cannot
  test the placement, whatever the slicing. Not looked into: the 0.035 % in the longitudinal metrics,
  which does not cancel between the families.
- P3, third ring (design, before any run; follows the gate of P2). Ring4 = ring2 with the bends after
  QF as one thin kick and the bends after QD in 16 slices, so that the placement of the QD family
  matters little and that of the QF family does not cancel. Step 0, control and gate as P2 (half and
  half against the PR within 1e-5, table closes within 1e-8; entrance against exit 1 % or more on at
  least one of the 8 metrics). Expected from the P2 diagnostic, not computed on this ring: about 10 %
  in eps_x. Tracking (gate met), interval and reading as P2. Added check before the reading: the
  tracking of ring4 with radiation and no excitation reproduces the damping constants of the twiss
  within 1 % (the tracking is valid on a thin bend). Limits as P2; in addition the ring is asymmetric
  by construction, far from a real lattice: the test says whether the split of the PR is right for a
  thin radiating kick, not how much it matters on a sliced lattice (0.014 % on ours, 3 % on the
  FCC-ee thin lattice by the PR's own statement, not checked here).
- P3 result (2026-12-31; CRIANN debug 3557570, array 3557580; `pr1025/p3/` on CRIANN and in the
  scratchpad: step0.py, damp.py, track4.py, read3.py, read3.log, pr1025_p3.png). Ring4: 4361 rows, qx
  8.862, qy 9.381, qs 0.0934, Q' 0. Control: pass (half and half against the PR 1.13e-6, limit 1e-5;
  table closes to 1.8e-15). Gate: met, entrance against exit 8.83 % in eps_x, 3.15 % in sigma_x
  (longitudinal metrics 0.02 % at most). kick_as_co against the PR: eps_x -0.009 %. Damping check
  (xtrack 0.120.2, mean radiation, 64 particles, 600 turns): x +0.006 %, y +0.003 %, zeta -0.001 %
  of the twiss: pass (1 %).
  Tracking (0.120.2, 16 seeds x 450 particles x 6000 turns, start from the half-and-half equilibrium,
  no loss; 95 % interval, Student t over 8 groups), tracking / placement - 1 [%], entrance, half and
  half, exit: start eps_x +8.775 +- 0.562, +3.752 +- 0.536, -0.827 +- 0.513; start sigma_x +3.026 +-
  0.217, +1.363 +- 0.214, -0.222 +- 0.211; mid sigma_x +2.984 +- 0.226, +1.322 +- 0.222, -0.263 +-
  0.219. These three metrics count (entrance against exit above the half width); the five
  longitudinal ones do not.
  Reading as written: NO VERDICT. The three placements are each excluded on the three metrics that
  count; the PR placement does not stand on this ring (eps_x 3.75 % below the tracking, 7 half
  widths). The tracking sits closest to "all at the exit" (1.05 to 1.6 half widths away).
  Outside the design, read in xtrack 0.120.2 (track_magnet.h, WITH_RADIATION;
  track_magnet_radiation.h): the tracking runs the step of the element, then emits the photons once,
  after it. On one thin kick that is the exit placement. So twiss (PR) and tracking place the
  excitation of a thin kick differently; the difference is 0.014 % on our rings with 5 slices per
  bend and 3.75 % in eps_x here. Which one is closer to a thick bend is not tested.
  The PR's test (tests/test_radiation_equilibrium_full.py, test_full_equilibrium_covariance, re-read
  in the diff): its reference applies half the variance before the transport and half after, the
  split of the code; it does not test the placement. Issue number: xsuite/xsuite#1060 (the PR text
  says "Fixes #1013").
  Deviations: step 0 on the PR head (0.122.0), damping check and tracking on 0.120.2 as the first
  check; damping check at 0.3 sigma with y at a tenth of x.
  Not explained: tracking against exit just outside its interval (eps_x -0.83 +- 0.51 %, sigma_x
  -0.22 +- 0.21 %); sigma_zeta +0.21 +- 0.15 % above every placement at both points (eps_zeta +0.36
  +- 0.31 %). Not run: tracking on the FCC-ee thin lattice, where the PR reports +-3 % between
  entrance and exit. Draft answer for the PR thread in `p3/DRAFT_ANSWER.md`, not posted.
  Consequence for this code: none in production (kick_as_co; lattice sliced).
- KNOWN_ISSUES 46 fix, step 1, runs (2026-12-31; CC flash, ccwslurm0314; `b46/b462.py`, b462.log,
  smoke.py, smoke.log, s3_b46_smoke.png).
  First submission (9cf2785; 1059119 to 1059128): the two reference arms completed, the eight jobs of
  the new code failed at the start. Two bugs of the step 1 code. (1) The kick points were written
  through the inputs group of the result file, closed since `_set_params`: now through
  `_rewrite_output` on a fresh run (2f4f809). (2) Every map with more than one kick point: the segment
  between the cavity exit (s 79304.231 m, the point of the local table and an existing cut) and the
  kick point at 79314.231 m holds no radiation, and its closed-orbit energy change came out at
  +2.776e-6 eV (1.4e-16 of p0c, the rounding of ptau); the negative share failed the assert of
  LineSegmentMap on the damping rate. Now: share 0 when the gain is below 4 eps p0c, an error naming
  the segment above that (99f417d). Wrong statement of mine in between, corrected: the fixed-energy
  maps had not passed with 16 points (three logs read out of eight). The end mails of the first ten
  jobs were not staged (job ids not registered on my side); found by one look at the queue.
  B46.2 Identity: PASS. Map 1e5 x 300 turns, reference 1059119 (56e7a0d) against new 1059790
  (2f4f809, WAKE_KICKS=1): 16 of 16 bunch datasets bit for bit. Lattice 2e4 x 100 turns, reference
  1059121 against new 1059791: 16 of 16. One kick point, the line end, weight 1. The change of
  99f417d acts only on a segment of negative share, which the one-kick map does not have (it built
  before the change); the identity was not rerun at 99f417d.
  Smokes (99f417d unless stated; map, 1e11, T0.2, equilibrium start, 1e5, 300 turns, seed 1), last
  50 turns, sigma_delta [1e-3], sigma_z [mm], emit_x [nm], emit_y [pm]: one kick (1059790) 1.185,
  5.300, 106.2, 68.3; n 8 with the RF table (1060803) 1.018, 4.866, 123.9, 63.1; n 16 with it
  (1060804) 1.017, 4.868, 108.7, 51.8; n 32 with it (1060805) 1.019, 4.870, 112.0, 52.4; n 16 all
  spread (1060806) 1.012, 4.859, 115.1, 51.2. No loss, f_out_window 0, weights of the spread points
  sum to 1 within 1e-12. With one kick sigma_delta rises through the 300 turns; with 8 to 32 kicks it
  stays near the start value with a synchrotron-period ripple. emit_x reaches 1e-7 m in all arms
  within 100 turns (the horizontal instability of the full table at 1e11, known). Not a result: 300
  turns, one seed, 1e5.
  Time per 100 turns at 1e5 on flash (4 ranks x 8 threads, mean of the 3 chunks, compile included):
  46 s at n 8, 59 s at n 16, 68 s at n 32 with the RF table, 77 s at n 16 all spread (one job each,
  shared node: not a scaling). The limits of B46.4 need a timing at 1e6, not taken here.
  Ramp smoke (1060807, map, n 16, default table, 300 turns): completes, 1e5 alive, all bunch
  datasets finite; cuts and frames built at the start of the cycle, as before the fix.
  Lattice smoke (1059796, 2f4f809, n 16 with the RF table, 2e4, 100 turns, matched start): completes;
  16 points at 0.0625 each (0.06248 and 0.06252), alternately in the arc dipoles (D_x 0.121 and
  0.132 m, beta_x 36 to 45 m) and in the straights (D_x 0; beta_x 77 and 187 m), the local table at
  the cavity exit. Seen, no verdict: 6590 of 20000 lost by turn 100 against 6252 with one kick (the
  one-kick arm is bit-identical to the code before); first loss at turn 59 against 84, emit_x x9 at
  turn 50 against x1.08. Matched start at 1e11 on the lattice is the known transient with losses at
  the 91 nm boundary; the earlier growth with 16 kicks is not explained and is what B46.3 tests at
  low intensity (consequence (g) of the design: longitudinal kicks at points with dispersion).
  Step 1 is complete: code, B46.1 pass, B46.2 pass, smokes run. Step 2 (B46.3) waits for the user.
- Decisions of the user (2026-12-31, evening): KNOWN_ISSUES 46 step 2 approved, and the earlier
  blow-up at 16 kicks is to be explained; CRIANN part 2 approved (remove the archived runs and the old
  environments, move the three other projects to the group space); PR 1025 result and draft to show;
  the node-group fix to explain.
- B46.3, set as run (step 2; written before the submission). `submit_wake_beta_bench.sh b463`: the
  run settings of the Q' 2 test (e11: IBS off, matched start, 5e4, 1024 turns, emittances x 0.01,
  centroid offset 0.1 sigma, natural chromaticity), table `heb_wake_rf800_ref.csv` (0.4 mm; the RF
  table is on its grid, not on that of the default `heb_wake_total.csv`), WAKE_DZ 7.547e-05 m (0.4 mm
  / 5.3, the table default). N 1e9, 2.5e9, 5e9, 1e10 with all columns and with the longitudinal
  column only (reference of r', KNOWN_ISSUES 35), plus the wake off, seeds 1 to 3. Arms: map one
  kick; map n 16 with the RF table; lattice n 16 with the RF table (the wake-off run is one per
  origin: without wake there is no kick point). 51 map jobs, 27 lattice jobs (4 x 28 cores, limit
  4 h 30 as step 6). Pass as designed: beta_eff of map n 16 against map n 1, and of lattice n 16
  against map n 16, within the seed limit or 2 %, both planes.
- E5, earlier blow-up with 16 kicks (design, before any reading or run). Seen in the smokes at 1e11,
  T0.2: emit_x rises earlier with 16 and 32 kicks than with one or 8, on the map (onset near turn 70
  against 100) and on the lattice (first loss at turn 59 against 84). The 8 points are the straights
  (D_x 0); from 16 on, half the points are in the arc dipoles (D_x 0.12 to 0.13 m).
  Rivals: (d1) seed: the longitudinal wake kick at a point with dispersion moves x by -D times the
  energy kick, which depends on z; the bunch gets a static x against z pattern of micrometres, above
  the shot noise of the centroid, and the same instability starts from a larger amplitude: same
  growth rate, earlier onset. (d2) rate: the dipolar kicks spread over points of different beta and
  phase raise the growth rate. (d3) the bunch is denser with 16 kicks (no artificial lengthening),
  which raises the rate. (d4) the frames or the insertion are wrong at the arc points (a bug).
  Reading of the stored smokes (free): exponential rate of emit_x minus its start over the rise from
  2 to 20 times the start value, per arm; first moment of x against z (mom_x order 1) over turns 5 to
  30, before any growth.
  Runs (CC flash, map, the smoke settings, 1e5, 300 turns, seed 1): X1, n 16 with the RF table,
  longitudinal column only (no transverse wake: d1 predicts the x against z pattern without growth;
  growth here would be d4); X2, n 16 with the RF table, all columns, map dispersion off; X3, one
  kick, all columns, map dispersion off (reference of X2).
  d1 holds if (i) the rates of the one-kick and 16-kick arms agree within 15 %; (ii) the pattern of
  X1 is present from the first turns and its size, over that of the one-kick arm, matches exp(rate x
  onset shift) within a factor 3; (iii) with dispersion off the onset of X2 is within 10 turns of
  X3. d2 or d3: rates differ by more than 15 % (d3 if sigma_z at the onset differs by the amount the
  rate needs; not separated further here). d4: growth in X1, or a pattern in X2.
  Limits: one seed, 1e5, the map only (the lattice has no dispersion switch); a seed effect is the
  machine's own physics if d1 holds (the wall is in the arcs), not an artefact.
- Decisions of the user (2026-12-31, night): PR 1025: "don't speculate. Run what needs to be run and
  explain what needs to be explained. and re-read both comments. Don't post anything yet"; CRIANN:
  the LIONS data is coordinated with the CIME session before anything is done to it; node groups:
  "ok do it" (the fix is approved; benchmark and issue entry below).
- P4, xtrack PR 1025, what the answer still asserts without a test (design, before any run).
  (a) Re-read through the API, today: the PR text, every comment of the PR and of xsuite/xsuite#1060.
  Recorded: what the +-3 % refers to (lattice, quantity, who measured it) in the author's words.
  (b) Which placement is closer to a thick bend (twiss only, seconds). Ring4 with the bends after QF
  in n = 1, 2, 4, 8, 16, 32, 64 slices (bends after QD at 64): eps_x and sigma_x for the three
  placements at each n, against their common value at n 64. Reported: the error of each placement
  against n and its exponent. Control: the three placements agree within 1e-4 at n 64, else n is
  raised. No criterion: it is a measurement; the statement in the answer is the table.
  (c) The residue against "exit" (eps_x -0.83 +- 0.51 %, sigma_x -0.22 +- 0.21 %) and sigma_zeta
  +0.21 +- 0.15 % above every placement. Rivals: (r1) statistics (16 seeds, 8 groups); (r2) the
  estimator (finite sample, 450 particles per seed: a covariance with the mean removed is low by
  1 / N = 0.22 %; read in the reading script before anything else); (r3) the tracking is not
  exactly the exit placement (the photon statistics taken at the particle's own field and angle
  after the kick); (r4) the start not yet forgotten or a slow drift. Test: 48 more seeds on ring4
  (64 in all, interval halved), the estimator read and, if biased, corrected with the correction
  stated; block means over turns 1000 to 3000 and 3000 to 6000 for (r4). Residue real if 0 stays
  outside the 64-seed interval after the estimator check; then (r3) is examined on the code, one
  cause named or the residue stated as open with its size.
  (d) FCC-ee thin lattice. Step 0 only (twiss, minutes): the three placements on the lattice the
  comment names, to reproduce its figure; the cost of a 16-seed tracking there is estimated from one
  short run (100 turns). Tracking is run if it fits in 16 jobs of at most 12 h on CRIANN; else the
  sentence on that lattice leaves the answer and the cost is reported.
  The answer is redrafted from (a) to (d): measured statements only, each with its number.
- KNOWN_ISSUES 49 (to enter with the fix), results differ in the last bits between CC processor
  sets (E2). Fix approved 2026-12-31: numpy's AVX-512 code paths off in the job environment
  (`NPY_DISABLE_CPU_FEATURES` in `_job_env.sh`, every site), feature names read from the numpy of the
  image, not from memory.
  B49, criteria before the run. Probe of E2 with the variable set, on one node with AVX-512 (class
  of 0155) and one without (0314): (N1) the hashes of exp, log, tan, arctan, power, dot are equal on
  the two nodes and equal to the E2 values of the set without AVX-512; (N2) the other hashes
  (sin, cos, sqrt, sum, the C library, the tracking) are unchanged from E2; (N3) numpy reports the
  AVX-512 features as disabled. Run code: lattice, 2e4, 100 turns, no wake, seed 1, plain
  `submit_tmci.sh` on both nodes with the variable: (N4) 16 of 16 bunch datasets bit for bit between
  the two nodes; control without the variable on the same two nodes: they differ (else the test
  does not see the effect, and N4 proves nothing). Reported: time per chunk with and without the
  variable on the AVX-512 node. Fail of N4 with N1 passing: another library dispatches on the
  processor; it is searched (BLAS threads, scipy), not patched blind. Tag only on a pass.
  Stated: runs on AVX-512 nodes change in the last bits from the tag on; no stored result is redone
  for it.
- E5 result (2026-12-31; stored smokes and CC flash 1062970 to 1062972 at c652bf4; `b46/e5_read.py`,
  e5_read.log, e5_fig.py, s3_e5.png). Onset turn (emit_x minus start above twice the start), rate per
  turn over the rise to 20 times: one kick 79, 0.1592; n 8 with the RF table 74, 0.1697; n 16 with it
  48, 0.1591; n 32 with it 52, 0.1583; n 16 all spread 43, 0.1567. X1 (n 16, longitudinal column
  only): no growth (emit_x 1.007 of the start at most). X2 (n 16, dispersion off): 80, 0.1593. X3
  (one kick, dispersion off): 79, 0.1589.
  Criteria of d1: (i) rates within 15 %: met (7 % at most). (iii) dispersion off, onset of X2 within
  10 turns of X3: met (1 turn). (ii) NOT met as written: the first moment of x against z over sigma_z
  at turn 1 is 8.9 um in X1 against 0.76 um with one kick, a factor 11.8, where exp(rate x shift)
  asks for 138 (shift 31 turns). Outside the design: the centroid itself (mean x) is 9.3 um at turn
  1 with 16 kicks (7.5 um in X1) against 0.03 um with one kick and with the dispersion off, a factor
  of about 290 at turn 1 and 25 at turn 2; it oscillates turn to turn (X1: +7.5, +2.0, -7.0 um).
  d4 is out (no growth without transverse wake; no pattern with the dispersion off). d2 and d3 are
  out by (i) (sigma_z at the onset 4.92 against 4.97 mm).
  Reading: located, not fully quantified. The earlier start needs the dispersion at the kick points
  (X2) and the transverse wake (X1); the growth rate does not change. With the wake at points with
  dispersion, the energy the bunch loses there moves its betatron coordinate by -D times the loss:
  about 2.8 um per arc point at 1e11 (D 0.13 m, 7 MeV per turn over 16 points, 20 GeV; estimate,
  not a fit). The bunch starts on the closed orbit without wake, so it starts off the orbit with wake
  and oscillates by micrometres from turn 1: a larger start amplitude for the same instability. It is
  the transverse counterpart of KNOWN_ISSUES 44 (start away from the stable point with wake).
  Not shown: the size of the seed against the onset shift (factor 12 or 290 by the measure, 138
  needed); which measure of the start amplitude the unstable mode takes. Limits: one seed, 1e5, map.
  Consequences. For B46.3 (1e10 at most, centroid offset 0.1 sigma at emittances x 0.01): the same
  orbit offset scales with N, about 0.9 um at 1e10 against an offset of the order of 1 um; the tune
  is read from the oscillation frequency, which a static orbit shift does not change, but the check
  is on the reading (reported with B46.3: centroid mean of the n 16 arms against the one-kick arm).
  For B46.4 (full table, 1e11): the horizontal blow-up starts 30 turns earlier, of 61000; the late
  state is what is read. Candidate fix, to propose with B46.4, not applied: start the bunch on the
  closed orbit with wake (transverse part of the equilibrium start).
- B49 result (2026-12-31; CC 1063249 to 1063254, jobping jp-1a6290, worktree xsuite_heb.v23-e2 at
  1c9887c with the edit of `_job_env.sh` uncommitted; `b49/b49_probe.py`, b49_read.py, b49_read.log).
  PASS on N1 to N4, control valid.
  Deviation, found before the jobs: np.dot does not follow numpy's dispatch. numpy bundles OpenBLAS
  0.3.30 (DYNAMIC_ARCH; scipy a second copy), which picks its kernel by processor: SkylakeX on a
  node with AVX-512 (read on the login node), Haswell with `OPENBLAS_CORETYPE=Haswell`. The fix is
  two variables: `NPY_DISABLE_CPU_FEATURES` with the nine AVX-512 names of `__cpu_dispatch__` of the
  image (AVX512F, AVX512CD, AVX512_KNL, AVX512_KNM, AVX512_SKX, AVX512_CLX, AVX512_CNL, AVX512_ICL,
  AVX512_SPR; none in the baseline SSE, SSE2, SSE3) and `OPENBLAS_CORETYPE=Haswell`. They reach
  python through the environment that apptainer exec passes (recorded by the probe inside the image).
  N1: exp, log, tan, arctan, power 1.5, dot equal on ccwslurm0155 (EPYC 9335) and ccwslurm0314 (EPYC
  7453) and equal to the E2 values without AVX-512. N2: the 10 other function hashes and the 64
  tracking entries unchanged from E2. N3: the nine names off on 0155 (sub-features AVX512VL, BW, DQ
  and others still listed by numpy; it dispatches on the group names). N4: lattice, 2e4, 100 turns,
  no wake, IBS on, seed 1, 4 ranks x 8 threads: 16 of 16 bunch datasets bit for bit between the two
  nodes (1063251, 1063252). Control without the variables (1063253, 1063254; the run script with one
  unset line): 14 of 16 differ, first at turns 22 to 27, at most 7.2e-5 in emit_x, 2.3e-5 in
  sigma_e, 1.7e-5 in sigma_z. Added: on 0314 the run with the variables is bit-identical to the run
  without, so the set without AVX-512 keeps its bits.
  Time per 50-turn chunk, with against without (jobs side by side on each node, not a clean
  timing): 314 against 363 s on 0155, 466 against 557 s on 0314. No slowdown seen.
  Not covered: other processor classes (EPYC 9745, 7302, Intel) and sites, runs with wake, the map.
  Not identified, and no longer needed on these two classes: which numpy call of the run code
  carried the difference.
  Committed with a guard added after the benchmark: the two exports only on x86_64 (the kernel name
  Haswell means nothing on the ARM nodes or the laptop); on x86_64 the exports are those tested.
  KNOWN_ISSUES 49 entered; tag v23.9.12. Site worktrees with runs in flight are not redeployed:
  B46.3 (xsuite_heb.v23-k46) runs without the variables, and its criterion (2 %) does not see them.
- B46.3, result (2027-01-02; step 2 of KNOWN_ISSUES 46; code c652bf4 for the three arms; CC lattice
  jobs of 1062973 to 1063050, map jobs 1083821 to 1083871, extraction 1084709; scratch
  `s3conv/b46`: b463_read.py, b463_read.log, s3_b463.png; CC archive `s3conv/b46/b463`).
  PASS as written. beta_eff (longitudinal-only reference, 3 seeds, mean +- std), x and y [m]:
  map n 1 56.17 +- 0.30, 69.098 +- 0.028; map n 16 55.95 +- 0.63, 69.628 +- 0.022; lattice n 16
  56.33 +- 0.54, 69.345 +- 0.063. Map n 16 against map n 1: x -0.38 % (inside the seed limit), y
  +0.77 % (outside the seed limit of 0.042 m, inside 2 %). Lattice n 16 against map n 16: x
  +0.67 % (inside the seed limit), y -0.41 % (outside the seed limit of 0.077 m, inside 2 %).
  The vertical differences are resolved beyond the seeds and pass by the 2 % clause only.
  Deviation: the 51 map jobs of the first submission (among 1062973 to 1063050) were refused
  after 15 s by the monitor memory guard (KNOWN_ISSUES 43: 25 GiB asked, 16 GiB requested by
  `submit_wake_beta_bench.sh`); resubmitted at the same commit with 32 GiB; script fixed (6ca9ca2).
  The reading takes the kick factor from the table of the runs (`heb_wake_rf800_ref.csv`).
  E5 check (centroid means over turns 0 to 1023, seed mean): map n 1 x +0.001 um at every N; map
  n 16 x -0.062, -0.060, -0.057, -0.050 um at 1e9, 2.5e9, 5e9, 1e10; lattice n 16 -0.029, -0.026,
  -0.022, -0.016 um; y 0.000 everywhere. The part that grows with N is +0.012 um at 1e10, where E5
  expected about 0.9 um; an offset of -0.06 um (map) and -0.03 um (lattice) is there at the lowest
  N. Neither is explained. Step 3 (B46.4) waits for the user.
- Taper and radiation flag in xtrack, understood (2027-01-01, exploratory; CRIANN 3559622, 3559673,
  3559679; `pr1025/p4/h/`: taper.py, taper2.py, taper3.py and logs). Code: in 0.120.2 and in the
  PR head (0.122.0, `track_magnet.h`) the taper of a magnet is applied only inside
  `if (radiation_flag)`. `configure_radiation(model=None)` drops radiation and taper together;
  the case met in F is a flag at 0 on some elements of a tapered lattice. xsuite_heb only uses
  the global switch. On the tapered FCC-ee H lattice (taper -0.78 to +0.80 %, as the delta of the
  closed orbit): first-order tune change without the taper of the quadrupoles +0.009 and -0.057,
  but the sum of the absolute terms is 4.1 and 20.6; single final-focus quadrupoles carry about
  1 in the vertical plane (qc1l2.2 -1.006, qc1l2.1 +0.990), with opposite signs on either side of
  the interaction point. One turn from the line start: with the taper, y + 1 um grows to 3.0 mm
  (factor 3000) and survives; with the flag at 0, y + 1 nm grows to 1.4 mm (factor 1.4e6) and
  y + 1 um is lost at s 65.3 km; the twiss fails ("No coordinates respond to variations of y").
  Reading: the lattice is linearly unstable without the taper of the final-focus quadrupoles; the
  small net tune change is a cancellation. Not reported upstream (decision of the user pending).
- P4 (d), follow-up H, Hb result (2027-01-02; CRIANN array 3559621, 16 of 16, no loss, 6.8 h per
  seed; `pr1025/p4/h/`: fcc_read_h.py, fcc_read_h.log, pr1025_p4h.png; the reader recomputes the
  interaction point from the G files and returns +8.844 +- 0.410 %, as (d)).
  Arc point (qd3.169..4): eps_x against "exit" +9.448 +- 0.343 % (entrance +16.29, half +12.76);
  sigma_x +3.185 +- 0.096 % (betatron and dispersive parts); median of J_x / ln 2 +6.48 +- 0.41 %,
  median against moment -2.70 +- 0.34 % (interaction point: +6.01 +- 0.58 %, -2.62 +- 0.32 %);
  kurtosis of the normalised x, px 3.142 +- 0.016, 3.140 +- 0.019 (3.125, 3.136).
  Against the criteria as written: k2 does not hold (0 is 27 intervals away: the excess is not
  local to the interaction point). k1 does not hold as written either: arc against interaction
  point +0.604 %, joint interval 0.535 %; "in between, reported". The difference is 1.1 joint
  intervals, with 8 groups per point; not explained, not pursued without a design.
  Observed, not a criterion: the density of J_x over the exponential of the exit placement is the
  same curve at the two points (0.95 at J_x 0, 2 near 7 eps_x, about 10 at 12 eps_x): the tail
  is heavier than any single exponential and is carried around the ring.
  Standing: k2 out; the excess is a property of the ring (9 % in the second moments, 6 % in the
  median); k3 partial candidate (+4.5 or +1.7 %), k4 not tested. The 8.8 % stays unexplained.
- P4 (d), follow-up H, first results (2027-01-01; CRIANN 3559619 Ha, 3559620 step 0 on the cycled
  lattice, 3559673 precheck; `pr1025/p4/h/`).
  Ha, as written: Gaussian mean of rad_int_eq_gemitt_x over the on-momentum value +4.51 %, inside
  the window (4.4 to 17.7 %): k3 stays, at the edge. eq_gemitt_x 6.01e-10, 6.88e-10, 8.34e-10 at
  -1, 0, +1 sigma; damping partition 1 - I4x / I2 1.151, 1.000, 0.849; I5x +1.74 % in the mean.
  Computed after the result, not a criterion: with the excitation and the damping averaged
  separately over the momentum (synchrotron period 32 turns against a damping time of 127) the
  excess is +1.70 %; the linear change of I4x cancels. Which average holds is not settled. The
  I4x term is carried by the quadrupoles, whose radiation made no difference in F.
  Hb, control met: on the lattice cycled to qd3.169..4 (s 9924.8 m, betx 16.0, bety 85.7, dx
  0.068) the placements give eps_x 6.8777e-10, 7.0924e-10, 7.3072e-10, within 0.012 % of those at
  the interaction point. Smoke passed; array 3559621 (16 seeds) running.
  Hc not run: with every sextupole at k2 0 the 4d twiss fails ("One-turn matrix is unstable"), no
  chromaticity read (the first precheck, in 3559619, set no sextupole: it looked among the line
  elements, the parents are not there). Another test of k4 is to be designed.
- P4 (d), follow-up H (design, 2027-01-01, before any run of it; decisions of the user: "I think
  we need to do the tests"; the answer on the PR waits for the explanation; it is to be in the
  user's voice).
  Literature (search by a subagent, references confirmed in Crossref or INSPIRE; abstracts only
  unless said): no document found with a several-percent excess of the tracked eps_x over the
  linear value on FCC-ee, SuperKEKB or CEPC. Named mechanism: equilibrium emittance raised by the
  chromaticity, K. Oide, H. Koiso, Phys. Rev. E 49, 4474 (1994), doi 10.1103/PhysRevE.49.4474;
  vertical emittance quadratic in the chromaticity, J. Tang, X. Huang, PRAB 25, 074002 (2022),
  doi 10.1103/PhysRevAccelBeams.25.074002. FCC-ee benchmark of tools (vertical emittance; matrix
  methods differ from tracking, "under investigation"): L. van Riesen-Haupt et al., IPAC'24 WEPR05,
  doi 10.18429/JACoW-IPAC2024-WEPR05 (text read).
  Hypotheses: (k1) the excess is an emittance of the whole ring; (k2) it is local to the line
  start (an interaction point); (k3) the excitation depends on the momentum (dispersion invariant
  in the dipoles off momentum), the static part of the chromatic mechanism; (k4) sextupole
  nonlinearity.
  Ha (twiss only, `pr1025/p4/h/h_twiss.py`, lattice without radiation and taper): 4d twiss with
  radiation integrals at delta0 from -4 to +4 sigma_pzeta in steps of 0.5; Gaussian mean of
  rad_int_eq_gemitt_x over its on-momentum value. Screening as step M: k3 stays if the excess is
  between 4.4 and 17.7 %, out below 0.9 %. Same job: chromaticities with every sextupole at k2 0.
  Hb (tracking, 16 seeds, as G): the same lattice cycled to start at the element of index
  n / 8 (middle of the first arc; name, betx, dx printed), step 0 (PR head) and tracking
  (0.120.2) on the cycled file, unchanged scripts. Control: the three placements of step 0 on the
  cycled line within 0.1 % of those at the interaction point in eps_x (the eigen-emittance is
  read at another point of the same ring; else reported and read against its own values).
  k1 holds if tracking against "exit" at the arc point is within the joint interval of the value
  at the interaction point (+8.84 +- 0.41 %); k2 holds if 0 is inside its interval; else in
  between, reported. Median estimate reported as in G.
  Hc (k4; tracking with the sextupoles off): run only if |chromaticity| x sigma_pzeta of Ha is
  below 0.1 in both planes; else not run, said so, and another test of k4 is designed.
- P4 (d), follow-up G, result (2027-01-01; CRIANN array 3559181, 16 of 16, no loss;
  `pr1025/p4/g/`: fcc_read_g.py, fcc_read_g.log, pr1025_p4g.png; 1.8e6 samples).
  Controls met: second moments equal (d) within 1.9e-15; eps_x of the snapshots against "exit"
  +8.864 +- 0.407 % ((d): +8.844 +- 0.410 %).
  c1 out (h1): with the optics and the orbit of step M at the pzeta of each particle, eps_x against
  "exit" +8.850 +- 0.406 %; against the on-momentum action -0.016 +- 0.006 %, the size predicted by
  step M. 6.2e-5 of the samples are beyond 4 sigma (clipped).
  c2 (h2) neither holds nor is out as written: the median of J_x / ln 2 against "exit" is
  +6.01 +- 0.58 % (0 outside), and it is 2.62 +- 0.32 % below the moment value. Estimates from the
  quantiles 0.25, 0.75, 0.9, 0.99: +5.2 +- 0.8, +7.4 +- 0.5, +9.4 +- 0.5, +14.9 +- 0.7 %. The excess
  grows with the amplitude; tails carry about 3 of the 8.8 %, the core is about 5 to 6 % above.
  Reported: mean J_x by third of |pzeta| against "exit": +8.5 +- 0.5, +8.6 +- 0.6, +9.4 +- 0.5 %.
  Not explained: the excess of the core. No hypothesis left in the design; the next one is to be
  written before any further reading of the stored coordinates.
- P4 (d), follow-up G, step M result (2027-01-01; CRIANN 3559179; `pr1025/p4/g/`: chrom.npz,
  chrom_read.py, chrom_read.log, pr1025_p4m.png). Control met: tapered 6d against on-momentum 4d,
  betx +0.53 %, alfx -3e-4. betx at the start moves by +3.5 % at -4 sigma and +14.3 % at +4 sigma,
  alfx by 0.03 at most. Predicted excess of eps_x: optics 0.004 %, orbit 0.013 %, sum 0.017 %,
  against a gap of 8.8 %. h1 is out at the screening level (below 0.9 %). Run G continues
  (smoke 3559180 passed, array 3559181 running); c1 and c2 are read as written.
- P4 (d), follow-up G (design, 2027-01-01, before any run of it; standing go of the user for tests
  that serve an explanation). Question: the 8.8 % of eps_x left by F. Hypothesis (h1): the optics
  at the observation point (line start, sigma_x 13 um) depend on the momentum; the prediction and
  the estimator use the on-momentum optics, so a beam matched at each momentum shows a larger
  second moment. Rival (h2): tails (g2 of F sharpened). Kept open: anything else.
  Step M (twiss only, CRIANN, `pr1025/p4/g/fcc_chrom.py`; analysis before tracking): lattice
  without radiation and without taper, 4d twiss at delta0 from -4 to +4 sigma_pzeta (1.0345e-3) in
  steps of 0.5; betx, alfx, x, px at the start. Predicted excess of eps_x for a beam of the same
  emittance matched at each momentum: Gaussian mean over delta of
  (bet0 gam(d) + gam0 bet(d) - 2 alf0 alf(d)) / 2 plus the orbit term
  (gam0 u^2 + 2 alf0 u v + bet0 v^2) / (2 eps), u = x(d) - x(0) - dx0 d, v likewise for px, eps the
  "exit" prediction. Control: betx and alfx of the 6d twiss of the tapered lattice (mean model)
  against the on-momentum 4d ones within 1 % of betx and 0.01 in alfx (else M is not read).
  Screening only, not a verdict: h1 stays if the predicted excess is between half and twice the
  gap (4.4 to 17.7 %); out at this level below 0.9 %. The estimate assumes the same emittance at
  every momentum and that the betatron motion follows the momentum adiabatically [UNVERIFIED].
  Run G (CRIANN, `g/fcc_track_g.py`, as arm on of F, seeds 1 to 16): also stores the coordinates
  of the 450 particles about the closed orbit every 20 turns after turn 1000 (250 snapshots).
  Controls: the second moments reproduce (d) for the same seeds within 1e-6; eps_x of the
  snapshots with the on-momentum optics against "exit" within the interval of (d) (+8.84 +- 0.41).
  Reading (8 groups, 95 % Student t, as before):
  c1 (h1): eps_x = mean of J_x with the optics and the orbit of step M interpolated at the pzeta
  of each particle, against "exit": holds if 0 is inside the interval; partly if the gap falls by
  more than 3 joint intervals and 0 stays outside; out otherwise.
  c2 (h2): median of J_x (on-momentum optics) / ln 2 against "exit": holds if 0 is inside the
  interval; out if it stays within its interval of the moment value.
  Reported: mean J_x by third of |pzeta|. None holds: stated open with its size.
- P4 (d), follow-up F, result (2027-01-01; CRIANN smoke 3558551, arrays 3558552 arm off 16 of 16,
  3558553 arm on 4 of 4; `pr1025/p4/f/`: fcc_read_f.py, fcc_read_f.log, pr1025_p4f.png). No loss.
  Controls met: arm on equals (d) for seeds 1 to 4 (second moments within 8e-16); arm off moves
  the zeta centroid from +0.0796 +- 0.0002 to +0.0298 +- 0.0002 sigma_zeta (153 standard errors).
  g1 does NOT hold: arm off against "exit" eps_x +9.57 +- 0.52 % ((d): +8.84 +- 0.41 %), sigma_x
  +4.85 +- 0.26 % (+4.48 +- 0.39 %). The gap does not fall; it rises by 0.67 +- 0.71 % in eps_x (by
  group), not resolved. sigma_zeta falls from +0.98 +- 0.15 % to +0.35 +- 0.18 %, eps_zeta from
  +1.15 +- 0.30 % to +0.44 +- 0.36 %.
  g2 holds as written, at the edge: kurtosis of the normalised x 3.133 +- 0.024, px 3.133 +- 0.031
  in arm on (4 seeds); 3.112 +- 0.019 and 3.125 +- 0.020 in arm off (16 seeds); zeta 3.044, pzeta
  3.000. The criterion does not say whether the core sits on the prediction: a kurtosis of 3.13 is
  met both by a tail (14 % of the particles at 1.7 times the variance) and by a nearly Gaussian
  beam larger as a whole. Not decided; c2 of G.
  g3 out: blocks of turns against "exit", arm on, eps_x +8.20 +- 1.84 % and +9.37 +- 1.57 %; arm
  off +9.50 +- 0.81 % and +9.61 +- 0.80 %.
  g4 out (amendment entry below).
  The prediction was not recomputed with the radiation off in the quadrupoles (the mean-model
  twiss of 0.120.2 moved by -2.8e-6). The normalised y and py have a kurtosis of several hundred
  (predicted eps_y 1.5e-46 m); not looked into.
  Not explained: the 8.8 % of eps_x (4.5 % of sigma_x) above the closest placement.
- P4 results, (a) to (d) (2027-01-01; scratch `pr1025/p4`: api/, scan_fig.log, read4.log, fcc0.json,
  fcc_read.log; CRIANN 3557952 scan, 3557857 48 seeds, 3557858 FCC-ee step 0, 3557953 FCC-ee
  tracking; figures pr1025_p4_slicing.png, pr1025_p4_residue.png, pr1025_p4_fcc.png).
  (a) Re-read through the API (PR 1025 open, head cb6a7fe; issue xsuite/xsuite#1060 open). The
  -3 % and +3 % are G. Iadarola's (2026-12-30): FCC-ee H test lattice, horizontal emittance with
  the excitation at the entrance and at the exit of each element, against the fast method;
  averaging gives about 0.01 % on the nominal thin lattice. ybtang123 (2026-12-30): the average is
  a trapezoidal rule for thick elements (second order in the slice length) and cancels the first
  order term across a thin bend. Neither comment compares with tracking. The test of the lattice
  in xtrack (`test_radiation_equilibrium_emittances.py`) compares tracking with 50 particles over
  400 turns within 10 to 30 %.
  (b) Placement against slicing (twiss, ring4 with the bends after QF in n slices; control at n 64:
  entrance / exit - 1 = -2.7e-6 in eps_x, limit 1e-4, pass). eps_x against the n 64 value [%],
  entrance, half, exit: n 1 -4.12, +0.76, +5.65; n 2 -1.32, +1.08, +3.47; n 4 -0.90, +0.26, +1.42;
  n 8 -0.48, +0.065, +0.61; n 16 -0.22, +0.015, +0.25; n 32 -0.075, +0.003, +0.081. Exponent in n
  over n 4 to 32: -1.19, -2.14, -1.37. The half and half placement is the closest to the thick
  bend at every n and converges at second order; the other two at first order.
  (c) Residue with 64 seeds (28800 particles): tracking / prediction - 1 at the start [%]: eps_x
  entrance +8.94 +- 0.27, half +3.91 +- 0.26, exit -0.68 +- 0.24; sigma_x +3.04 +- 0.11, +1.38 +-
  0.11, -0.21 +- 0.11. The tracking of a thin bend follows the exit placement, with a residue that
  is real as written (0 outside the interval). The two blocks of turns agree (exit eps_x -0.63 +-
  0.48 and -0.62 +- 0.35, 48 seeds): r4 out. r1 out. r2 out for eps_x and sigma_x (the estimator
  has no 1 / N bias); the static zeta offset (0.035 sigma) accounts for 0.063 of the +0.20 % of
  sigma_zeta, the rest (+0.14 +- 0.08 %) stays. Follow-up Q below.
  (d) FCC-ee H thin lattice. Step 0 (PR head, 114891 rows): eps_x against kick_as_co: entrance
  -3.035 %, half -0.010 %, exit +3.016 %, PR -0.010 %: the figures of the comment are reproduced.
  Cost 4.0 s per turn for 450 particles: tracking run (16 seeds x 450 x 6000 turns, 0.120.2, 6.6 to
  6.8 h each, no loss). Tracking / prediction - 1 [%], entrance, half, exit: eps_x +15.64 +- 0.44,
  +12.14 +- 0.42, +8.84 +- 0.41; sigma_x +7.70 +- 0.40, +6.05 +- 0.39, +4.48 +- 0.39; sigma_zeta
  +0.98 +- 0.15 for the three (+0.66 with the static offset, 0.080 sigma, removed); sigma_pzeta
  +0.17 +- 0.15; eps_zeta +1.15 +- 0.30. NOT expected: the tracking is above the three placements
  by more than their spread (6 %); the order is the one of ring4 (exit closest), but this run does
  not test the placement on this lattice. Not explained. Follow-up F below.
- P4 (d), follow-up F (design, 2027-01-01, before any run of it; standing go of the user for tests
  that serve an explanation). Question: why the tracking on the FCC-ee lattice is 8.8 % above the
  closest placement in eps_x. Rivals: (g1) radiation of off-axis particles in the quadrupoles and
  sextupoles, absent from the linear prediction; (g2) the second moments are raised by tails
  (nonlinear lattice), the core is not; (g3) not yet at equilibrium (damping 127 turns, 1000
  dropped); (g4) the prediction (0.122.0, PR head) and the tracking (0.120.2) do not see the same
  linear lattice.
  Runs (CRIANN, `pr1025/p4/f/fcc_track_f.py`, 450 particles, 6000 turns): arm off, seeds 1 to 16,
  radiation_flag 0 on the 23220 quadrupole and 2368 sextupole thin slices after each
  configure_radiation; arm on, seeds 1 to 4, as (d). Both store the two blocks of turns and the
  fourth moments of the normalised coordinates.
  Controls: arm on reproduces the second moments of (d) for the same seeds within 1e-6 relative;
  arm off moves the zeta centroid by more than 3 standard errors from (d) (else the flags did
  nothing and the arm proves nothing).
  g1 holds if eps_x and sigma_x of arm off against "exit" have 0 inside their intervals; partly if
  the gap falls by more than 3 intervals and 0 stays outside. g2 holds if the kurtosis of the
  normalised x or px in arm on is above 3.1 (out if within 3 +- 0.05). g3 holds if the blocks
  differ by more than their joint interval in arm on. g4: eq_gemitt_x of kick_as_co printed by
  0.120.2 in the job against 7.0923e-10 of the PR head; holds if they differ by more than 0.1 %.
  None holds: stated open with its size; the sentence on this lattice in the answer says only what
  was measured.
- P4 (c), follow-up Q, result (2027-01-01; CRIANN 3558481 step 0, array 3558482, 64 of 64; control
  3558611; `pr1025/p4/q/`: read4q.log, step0q_3558481.log, shareq_3558611.log, pr1025_p4q.png).
  Step 0 with the radiation off in the quadrupole and sextupole slices: rebuild against the PR 4.1e-7,
  table closes to 2.1e-15, entrance against exit 8.83 % in eps_x.
  As written: r5 does NOT hold (Q1 and Q2 met, Q3 missed).
  Q1 met: tracking / exit - 1, 64 seeds: eps_x +0.201 +- 0.386 %, sigma_x +0.075 +- 0.136 % (start),
  +0.061 +- 0.144 % (mid); with the radiation on everywhere it was -0.676 +- 0.243 %, -0.207 +- 0.108 %,
  -0.219 +- 0.107 %.
  Q2 met: zeta centroid +0.00618 +- 0.00031 sigma_zeta (standard error over the 64 seeds) against the
  RF curvature term 0.00566: 1.7 standard errors; with the radiation on everywhere +0.0353 +- 0.0003.
  Q3 missed: the exit prediction of step 0 moves from P3 by -0.166 % in eps_x, +0.081 % in eps_zeta,
  -0.046 % in sigma_x, +0.040 % in sigma_zeta (limit 0.05 %). The premise of Q3 was wrong: the linear
  prediction holds a part of the quadrupole radiation. The energy loss per turn is unchanged to 7
  digits (3.455632e8 eV); the cause of the move was not looked into.
  Control: the share of the excitation in qf, qd, sf, sd is 0 in step 0; it is uninformative, since the
  share is 1e-12 or less with the radiation on everywhere (closed orbit centred in the quadrupoles).
  Reported: sigma_zeta +0.032 +- 0.056 %, eps_zeta +0.026 +- 0.106 %, sigma_pzeta -0.006 +- 0.056 %
  against the prediction (radiation on: sigma_zeta +0.202 +- 0.081 %); the two blocks of turns agree.
  Size in the tracking: eps_x rises by 0.72 % when the quadrupole and sextupole radiation is switched
  off, a shift of +0.88 % against the prediction, where the estimate of the design gave 0.26 %
  (compatible only at the edge of the intervals).
  Reading outside the criteria: the residue against the exit placement and the zeta centroid offset
  both go away without the radiation in the quadrupoles and sextupoles. Not explained: the move of
  the linear prediction at unchanged loss; the factor of about 3 between the measured shift and the
  estimate.
  Deviations: first launch stopped on a slice-count assert (1120 flagged slices, not 800), no number
  read; two jobs of the main session (3558477, 3558478) cancelled by the fork as duplicates, then
  rerun as 3558481, 3558482; control job added after the tracking was read; in read4q.log the block
  headed "16 seeds of P3" is seeds 1 to 16 of this run.
  Draft answer for the PR thread redrafted in `pr1025/p4/DRAFT_ANSWER.md`: measured statements only;
  on the FCC-ee lattice it states the measurement and that it is not explained. Not posted.
- V3b, sixth run read (2027-01-01; CC 1030171, T0.2 at 3e10, halved grid; `mech/vfp_v3b.py`, same
  reading). Window mean of sigma_delta +197.7 % above natural (base grid +247.4 %), range 2.56 to
  3.75 of natural, density minimum -0.80 % of the peak in the window (-7.6 % over the whole run).
  Halved over base 0.857 (T0.4 at 3e10: 0.968). Step 2e10 to 3e10 on the halved grid: T0.2 x2.80,
  T0.4 x1.22. T0.2 over T0.4 on the halved grid: 1.0000, 0.383, 0.876 at 1, 2, 3 e10. Verdict of
  step 1 unchanged: not clean over the six runs (the two misses at 2e10). No step 2.
- P4 (d), follow-up F, method of arm off amended before any result (2027-01-01). The smoke
  (CRIANN 3558483, 20 turns) stopped in the twiss: "No coordinates respond to variations of y".
  Probe 3558484: with radiation_flag 0 on the slices (or on the parents), a particle at y = 1 um is
  lost within one turn. Cause read in the code (0.120.2, `track_magnet.h`): the taper of a magnet
  is applied only where its radiation flag is set, so the switch removed the taper of every
  quadrupole and sextupole (-0.78 % to +0.80 %). Amended method: the taper of the slices is folded
  into the strength of their parent (the slices of one parent share it within 3e-17), then the flag
  is set to 0. Probe 3558486 (twiss, mean model) before against after: qx, qy within 4e-12, eq_gemitt_x
  -2.8e-6, eq_gemitt_zeta +1.1e-6, energy loss -2.9e-9, beta beat 6e-8 at most; the job asserts
  qx, qy, eq_gemitt_x within 1e-5. Criteria and controls of F unchanged.
  g4 is out (same probe): kick_as_co of 0.120.2 gives eq_gemitt_x 7.09233e-10, the PR head
  7.09233e-10.
- P4 (c), follow-up Q (design, 2026-12-31, before any result of it; standing go of the user for
  tests that serve an explanation). Reading with 64 seeds (`pr1025/p4/read4.log`): the residue of
  the tracking against "all at the exit" is real as written: eps_x -0.676 +- 0.243 %, sigma_x
  -0.207 +- 0.108 % (start), -0.219 +- 0.107 % (mid); sigma_zeta +0.202 +- 0.081 % as stored,
  +0.139 +- 0.081 % with the static centroid offset removed. The two blocks of turns agree (r4
  out). The estimator takes the moments about the twiss closed orbit, so it has no 1 / N bias; the
  static centroid offset accounts for 0.063 % of sigma_zeta only (r2 out for eps_x and sigma_x).
  Rival (r5): radiation of off-axis particles in the quadrupoles, which the linear twiss does not
  hold. Estimate (zoff.py, CRIANN 3557951): mean extra loss 2.60e-3 of U0; with the RF curvature
  it gives a zeta centroid of 1309.5 um against 1315 um measured. Derived here, not from a source
  [UNVERIFIED]: the same loss lowers eps_x by 0.26 %.
  Test Q: ring4 with the radiation off in every quadrupole and sextupole slice (radiation_flag 0,
  set again after each configure_radiation), in the twiss (step 0, PR head) and in the tracking
  (0.120.2). 64 seeds x 450 particles x 6000 turns, estimator and interval as (c).
  r5 holds if, all three: (Q1) tracking / exit - 1 for eps_x and the two sigma_x has 0 inside its
  interval; (Q2) the zeta centroid over sigma_zeta equals the RF curvature term alone (0.0057)
  within 3 standard errors; (Q3) the exit prediction of step 0 moves by less than 0.05 % from P3
  (the linear prediction does not hold the effect). Control: the share of the excitation in the
  quadrupole and sextupole slices is 0 in step 0. Reported: sigma_zeta and eps_zeta against the
  prediction. Not r5: the residue stays, stated open with its size.
  First launch (CRIANN 3558002) stopped in the script before any number: it asserted 800 slices
  with a radiation flag and found 1120. The count is printed by type instead; no result was read.
- Decisions of the user (2026-12-30, evening): NaN in the samples and tunes of lost particles: yes.
  Timeout margin from the measured chunk time: yes. LQ47d: not accepted before the excess over the
  formula and the scatter are understood. The 91 nm boundary: no validity bound; explain, then fix.
- KNOWN_ISSUES 48, samples and tunes (fix and benchmark B48b, criteria before the runs).
  Fix: in `_track`, the phase-space samples of Rank 0 are NaN where the monitor state is not above 0; in
  `_compute_statistics`, no NAFF tune (NaN) for a sampled particle that is not alive at every row of the
  chunk. `analysis_ramp.ipynb`: nanmin, nanmax in the six lines that take limits of the samples (the
  tune readers already mask non-finite values: interplay cell 10, spacecharge cells 9, 11, 13).
  Unit level (done before the runs): `tests/test_stats_losses.py` gains a tune check (NaN for the 288
  lost of 1000 sampled, NAFF value for the rest): passes on the fix, fails on the code before.
  Runs (CC flash, new worktree at the fix commit, driver of B48): N = L100 of B48 (lattice, 120 nm, 300
  turns, chunk 100) with COMPUTE_TUNES=1; M2 = M of B48 (map, 4000 turns, no loss).
  Pass, all: (Q1) for each of the 5000 sampled particles of Rank 0 and each turn t below 200, the six
  sample datasets are NaN if and only if the particle object gives it lost with at_turn below t (the
  convention of P2 of B48); (Q2) where not NaN, the samples are bit-identical to those of 1030157; (Q3)
  the 16 bunch datasets of N are bit-identical to 1030157 (same flash node group); (Q4) tunes/qx and
  qy of N: for each chunk, NaN if and only if the particle (rank r, index drawn with seed 1 as the code)
  is lost with at_turn below the last turn of the chunk; (Q5) M2: bunch datasets and samples
  bit-identical to 1015933, no NaN; (Q6) the limits of the notebook (nanmax of |sample| times 1.12) are
  finite on N. Control: 1030157 (code before) fails Q1 (zeros and repeats where N must hold NaN).
  Submitted 2026-12-30 (CC flash, worktree xsuite_heb.v23-m49 at 56e7a0d): N 1050885, M2 1050886.
  B48b result (2026-12-31; `a120/b48b.py`, b48b.log, s3_b48b_20261231.png): PASS as written. Q1: NaN in
  451842 sample entries, exactly those of the 2310 sampled particles lost within the 200 sample turns
  (particle object, at_turn below t). Q2: the other samples bit-identical to 1030157. Q3: 16 of 16 bunch
  datasets identical to 1030157. Q4: tunes NaN for 1854 of the 4000 sampled particles in each of the
  three chunks, exactly the lost ones. Q5: M2 identical to 1015933 in the bunch datasets and the samples,
  no NaN. Q6: the notebook limit is finite (the old expression gives nan). Control: 1030157 fails Q1 (no
  NaN; zeros in 441684 of the 451842 entries, a repeat of the first chunk in the rest).
  KNOWN_ISSUES 48 is closed with this, apart from the list of the stored runs with losses. Tag v23.9.11.
- LQ47c control, s 1 (1026767, resumed as 1043057 on ccwslurm0359; read 2026-12-31): 4000 turns written;
  14 of 16 bunch datasets differ from LQ47b (1015930) and from the LQ47d on arm (1033492) at rounding
  level, growing to 4.9e-7 in emit_x and 6.8e-8 in emit_y: the node-group difference of C47c, smaller at
  the smaller amplitude. Not separated here: the resume (plain script) from the node group.
- Timeout margin (change and benchmark BM, criteria before the run). Not a KNOWN_ISSUES entry (no result
  is wrong; runs stop early on short queues): no tag.
  Change: `ExperimentManager` margin = max(floor, 2 x (longest chunk + longest write and checkpoint
  measured in this job)), at most half the job limit; floor 300 s, the lead of the scheduler warning
  (signal=B:USR1@300 in every submit script); `--timeout-margin` sets the floor. The factor 2 covers a
  next chunk and write slower than any seen; measured spread within a run in hand: chunk times of LQ47d
  (tqdm running means) 534 to 604 s, max over median 1.06. Not covered by a factor 2: a chunk more than
  twice the longest before it (onset of an instability with per-chunk cost that jumps: not seen so far);
  the scheduler warning and the batch-level resubmit of `_resubmit_lib.sh` remain behind it.
  Run BM: plain `submit_tmci.sh`, lattice, no wake, 2e4 macroparticles, 800 turns, chunk 50 (about 274 s
  per chunk on flash, B48 L50), flash 1 h, AUTO_RESUBMIT=1.
  Pass, all: (M1) the first job stops itself: status interrupted, exit code 2, Slurm state not TIMEOUT;
  (M2) its checkpoint turn is above 250 (the turn where the old margin stopped B48 L50 on the same
  queue); (M3) the margin printed at the stop equals 2 x (longest chunk + write) of its own line within
  1 s and the time left at the stop is below margin plus one chunk; (M4) the job ends before its limit
  (Elapsed below 1 h); (M5) the resumed job completes: 800 turns written, n_alive 20000 at every turn.
  Not covered: chunks longer than 15 min (the case the old 1800 s was sized for; the new margin is larger
  there by construction), sites other than CC.
- LQ47c is void: the driver did not switch the quadrupole radiation off (found 2026-12-30, before the
  reading). The run code slices the lattice; after `configure_radiation` every slice carries its own
  radiation flag (xtrack `line.py`: the flag is written to every element that has one; a slice follows
  its parent only at flag 10). The driver set flag 0 on the 2787 parent Quadrupole elements only. Toy
  line (`i48/toy_quadrad.py`: drift, sliced quadrupole, bend, 20 GeV, mean radiation; a particle at x =
  5 mm): relative energy change -7.1028e-7 with radiation on, -7.1028e-7 with the parent at 0 (the LQ47c
  driver), -1.1263e-7 with parent and slices at 0, equal to the on-axis value (bend only). The check
  quoted in the LQ47c design (same energy loss and damping rates with the flag off) was read as "the
  quadrupoles do not change the linear rates"; it was the sign that nothing was off.
  The three runs (1026767 to 1026769) are left to end: with the same seed and no quantum noise they must
  repeat the LQ47b lattice arms. Control at the reading: bunch datasets identical to 1015930 to 1015932;
  a difference would have to be explained.
- LQ47d (design, before the runs): LQ47c with a driver that works, both arms on the fixed code.
  Driver `a120/loss.py` with E47_NOQUAD=1: flag 0 on the Quadrupole elements and on every slice whose
  parent is one, after each `configure_radiation`; the counts by class are printed; the loss record of
  A120 is written for every arm. Checked on the toy above (the same test).
  Arms: s = 1, 10, 20, quadrupole radiation on and off: 6 runs, cef4436 (KNOWN_ISSUES 48 fixed, so
  n_alive and the moments hold with losses), otherwise as LQ47c (seed 1, 2e4 macroparticles, 4000 turns,
  mean radiation, no wake, Q' 0, htc, about 6 h each).
  Quantity, metric, prediction and reading: those of LQ47c, unchanged (D_s = g_s on - g_s off; slope of
  D_s over turns 500 to 3999 times 3499; at s 20, D / P within 0.8 to 1.2: the lattice carries the term;
  below 0.5: the map term overstates; else partial). Validity, unchanged: loss at most 0.1 % in each arm
  (now from the loss record of all ranks), rms of D_20 about its line below 1.2e-4. No turn is left out
  (the mask of issue 48 is not needed on the fixed code).
  Added control: the off arms must differ from the on arms (D_20 not identically zero), and the on arms
  must have the bunch datasets of LQ47b where no particle is lost (the fix does not touch such a run).
  Submitted 2026-12-30 (CC htc, limit 12 h, worktree xsuite_heb.v23-i48 at cef4436, untracked driver): on
  s 1, 10, 20: 1033492, 1033494, 1033496; off: 1033493, 1033495, 1033497.
- LQ47c control, reading (2026-12-30): fails as written for s 10 and s 20; s 1 not read yet.
  1026768 (s 10) and 1026769 (s 20) ended; 14 of the 16 bunch datasets differ from the LQ47b lattice arms
  1015931 and 1015932 (n_alive and f_out_window are identical; same commit fcf2ff1, same seed, same recorded
  inputs). Size: the means differ from turn 1 at the storage resolution (float32, mean_x 2e-8 of its
  largest value), the difference grows: at turn 3999 emit_x 2.3e-6 (s 10) and 1.0e-5 (s 20), emit_y 2.0e-7
  and 1.3e-6, sigma_e below 6e-8. 1026767 (s 1) stopped itself at turn 3600 (12 h limit less the 30 min
  margin; 10.6 s per turn on ccwslurm0359 against 8 s for the two others and 5.4 s for LQ47b) and
  resubmitted itself as 1043057 (AUTO_RESUBMIT was left at 1; the resume runs the plain submit_tmci.sh,
  which is the same physics since the driver is void).
  Checked at once (local, plain xtrack, `lq47/ctl47c.py`, the lattice sliced as the run code, one turn,
  two particles, mean radiation): the 2787 Quadrupole elements of the element dict are 2744 parents of
  slices and 43 that have no slice in the line; none is in the line. Flag 0 on all of them changes delta
  and x after one turn by exactly 0. Flag 0 on parents and slices (LQ47d) changes delta by 1.1e-7 at
  x = 0.88 mm (1.7e-3 of the loss per turn). So the first guess (some quadrupoles left unsliced and
  switched off by the driver) is out.
  Rivals left: (n1) the node type: LQ47b ran on ccwslurm0155 and 0156 (128 cores), LQ47c on ccwslurm0360
  (112 cores); a different rounding in the compiled kernels or the libraries, amplified by the motion
  (larger at s 20, where more particles sit near the 70 to 90 nm boundary of A120b). The identical pair
  of B48 (1030157, 1031746) ran on two 112-core nodes. (n2) the driver changes something inside the run
  code that the plain xtrack check does not see. (n3) two runs of the same code on the same node type are
  not identical beyond 300 turns (B48 covers 300 turns only).
- C47c (design, before the runs): which of n1, n2, n3 makes LQ47c differ from LQ47b.
  Runs: s 10, 100 turns, the arguments of LQ47b otherwise (seed 1, 2e4 macroparticles, mean radiation,
  no wake, Q' 0, chunk 100), worktree xsuite_heb.v23-t46 (fcf2ff1), CC flash (one node, ccwslurm0314,
  112 cores). P: the LQ47b driver (`e47_epsx.py`). Q: the LQ47c driver (`e47_noquadrad.py`).
  Quantity: the 16 bunch datasets over turns 0 to 99, compared bit for bit.
  Readings. P against Q: identical, the driver is void in the run code too (n2 out); different, n2 holds.
  Q against the first 100 turns of 1026768 (112 cores): identical, the same node type repeats the run
  over 100 turns; different with P = Q, n3 or a dependence on the turn count, to separate with a second Q.
  P against the first 100 turns of 1015931 (128 cores): different from turn 1 at the float32 level as
  LQ47c was, with P = Q: the difference follows the node type and not the driver (n1); identical: n1 out.
  Assumed: the first 100 turns do not depend on the number of turns asked (mean radiation, no noise).
  Not covered: n3 beyond 100 turns; the processor models of the nodes (not read, only the core counts).
  What it changes: LQ47d compares on and off arms run on any htc node. If n1 holds, a difference of the
  size above (1e-5 in emit_x, 1e-6 in emit_y at s 20) sits under every paired comparison across node
  types; it is to be set against P_20 = 6.2e-4 (2 parts in 1000 of it) and quoted with the LQ47d result.
  Submitted 2026-12-30 (flash, ccwslurm0314): P 1043102, Q 1043103.
- C47c result (2026-12-30; `lq47/c47c.py`, c47c.log, s3_c47c_20261230.png): n1 holds, n2 is out.
  P against Q: 16 of 16 datasets identical over 100 turns: the LQ47c driver is void in the run code too.
  Q against the first 100 turns of 1026768 (ccwslurm0360): 16 of 16 identical. P against the first 100
  turns of 1015931 (ccwslurm0155): 11 of 16 differ, mean_x from turn 1, emit_x from turn 11, at the
  float32 level, as LQ47c did. The difference follows the node and not the driver.
  Found at the LQ47d reading: the LQ47d on arms (ccwslurm0373, 512 cores, cef4436) are identical in 16 of
  16 datasets over 4000 turns to the LQ47b arms 1015930 and 1015931 (ccwslurm0155, 128 cores, fcf2ff1).
  So two groups of nodes: 0155, 0156, 0373 on one side, 0314, 0360, 0363 on the other; within a group
  the runs repeat bit for bit (4000 turns in the first, 300 in the second), across groups they differ
  from turn 1 at rounding level and reach 1e-5 in emit_x, 1e-6 in emit_y after 4000 turns at s 20. The
  core count is not the label (128 and 512 agree). Not shown: what differs between the groups
  (processor model, instruction set used by the compiled kernels or the libraries: not read); n3 beyond
  300 turns in the second group. The assumption on the turn count held (Q equals a 4000-turn run).
  LQ47c s 1 (1026767, resumed as 1043057): not read yet.
- LQ47d result (2026-12-30; six runs COMPLETED in their first job on ccwslurm0373, 1033492 to 1033497;
  `lq47/lq47d.py`, lq47d.log, s3_lq47d_20261230.png). As written: no verdict at s 20, the validity
  criterion on the scatter is missed.
  Checks: the three off logs carry "radiation off in {Quadrupole 2787, ThinSliceQuadrupoleEntry 2744,
  DriftSliceQuadrupole 16464, ThinSliceQuadrupole 13720, ThinSliceQuadrupoleExit 2744}", the on logs
  none. Loss from the dumps of all ranks: 0, 0, 0, 0, 5, 5 of 20000 (s 20: 0.025 %, on and off): at most
  0.1 %, met. Controls: the off arms differ from the on arms (max |D_20| 1.7e-3); the on arms at s 1 and
  s 10 (no loss) are identical to LQ47b in 16 of 16 datasets; at s 20 (5 lost) they differ from turn 100
  on, as the fix of issue 48 must make them.
  Metric (slope of D_s over turns 500 to 3999 times 3499) against the prediction:
  s 10: D -0.0323 %, P -0.0291 %, D / P 1.109, rms of D about its line 6.3e-5.
  s 20: D -0.0707 %, P -0.0621 %, D / P 1.137, rms of D about its line 1.92e-4.
  The rms at s 20 is above the 1.2e-4 of the design: no verdict as written. Had the criterion been met,
  1.137 reads "the lattice carries the term at the size the map gives it" (0.8 to 1.2).
  Reported as designed: slope of g_s with the quadrupole radiation off +0.0185 % at s 20 and -0.0049 % at
  s 10 (on: -0.0521 % and -0.0371 %); two-turn metric D(3999) - D(500): -0.0457 % (s 20), -0.0259 % (s 10).
  After the reading (not the designed criterion, to be judged): the scatter of D is the oscillation of
  period about 4.4 turns seen in emit_y on the lattice, growing along the run, close to uncorrelated from
  turn to turn (lag-1 correlation 0.07 at s 20, 0.16 at s 10). The rms about the line then says little on
  the slope: for uncorrelated scatter the standard error of slope times 3499 is rms sqrt(12 / 3500) =
  1.1e-5 at s 20, 1.6 % of D. Half windows give D / P 1.125 (500 to 2250) and 1.076 (2250 to 3999) at s 20,
  1.058 and 1.204 at s 10; windows from 100 and from 1000: 1.146 and 1.120 at s 20. Slopes over blocks of
  500 turns scatter by 0.049 % (s 20): the two-turn or short-window metrics are noise limited, the line
  over the window is not.
  Reading proposed (user decision, since the validity criterion as written is missed): the lattice
  shows the amplitude-dependent vertical damping of issue 47 when its quadrupoles radiate and loses it
  when they do not; size 1.08 to 1.15 of the formula at s 20 and 1.06 to 1.20 at s 10 depending on the
  window. Consistent with the map term being the lattice's, 10 to 15 % larger on the lattice in this run;
  that excess is not explained (one seed, mean radiation; candidates not tested: the optics functions in
  S_x, S_y taken at the thick lattice, the sextupole radiation, the horizontal emittance entering through
  dispersion). Limit unchanged: both models use the xtrack radiation; the physics rests on the derivation
  and arXiv:1811.04554. Node rounding (C47c) is 2 parts in 1000 of P_20 and both arms ran on one node.
- A120b (design, before the runs): what sets the 91 nm boundary, measured without the run code.
  Rivals: (b1) the lattice design: sextupoles and optics at Q' 0, a 4d dynamic aperture; (b2) the thin
  slicing of the run code (Teapot 2, bends 3, quadrupoles 5, sextupoles 3, tunes rematched: KNOWN_ISSUES
  22): the thick lattice would hold more; (b3) radiation or synchrotron motion (quadrupole radiation,
  arXiv:1811.04554): no boundary without them; (b4) the Q' 0 setting: the lattice as stored (Q' 2) would
  hold more.
  Instrument: plain xtrack on the lattice file (`a120/grid.py`; from the run code only the slicing
  strategies and the knob names), single particles, longitudinal motion frozen, no radiation, 100
  turns. Grid: start J_x 30 to 180 nm in steps of 5 nm, 16 betatron phases, J_y 50.8 pm, delta 0 and
  +-1e-3 (the start spread of the runs): 1488 particles. Start actions checked against the twiss of each
  arm (ratio 1 within 1e-10 in the two-turn smoke).
  Arms: S0 sliced and matched as the run code (tunes, then Q' 0); T0 thick lattice, Q' 0 with the same
  sextupole pairs; T2 thick lattice as stored (Q' 2).
  Quantity: at each J_x and delta the fraction of the 16 phases lost; J_half = J_x where it passes one
  half (linear interpolation), J_first = lowest J_x with a loss.
  Readings (delta 0). Second instrument: S0 with J_half within 20 % of 91 nm: the boundary of the runs
  is the 4d dynamic aperture of the sliced lattice at Q' 0, and neither radiation nor synchrotron motion
  is needed (b3 out); J_half above 109 nm or no loss up to 180 nm: b3 stays, and the bunch runs are
  repeated with the quadrupole radiation off. Slicing: T0 J_half within 20 % of S0: b2 out, the limit
  is the lattice's; T0 above 1.5 times S0 or no loss: b2 holds, the slicing of the run code makes the
  limit, a model defect to enter in KNOWN_ISSUES with a fix to design. Between: partial. Q' setting: T2
  against T0, same thresholds for b4.
  Reported: J_half and J_first at the three delta, turn of loss, plane of loss.
  Seen before this design was written: the two-turn smoke of T2 and T0 on the laptop printed 90 and 91
  of 1488 lost in 2 turns; not broken down by J_x.
  Limits: 4d, 100 turns, ideal lattice, one J_y, 16 phases; a boundary finer than 5 nm is not resolved.
  The fix follows the reading: if b1, the lattice cannot hold the saturated map states and the map needs
  a stated validity bound or a loss model; if b2, the lattice model of the run code is to be corrected.
  Submitted 2026-12-30 (CC flash, 8 threads, worktree xsuite_heb.v23-i48, untracked script): S0 1033489,
  T0 1033490, T2 1033491.
  A120b result (2026-12-30; three runs COMPLETED in 4 to 7 min; `a120/a120b.py`, `a120b.log`, figure
  `s3_a120b_20261230.png`). Matched: S0 167782 elements, tunes 368.225 / 283.290, Q' 0; T0 Q' 0; T2 Q' 2.
  Lost of 1488 in 100 turns: S0 761, T0 759, T2 762; all state -1, 90 to 92 % in x, median turn 3.
  J_half at delta 0: 96.2 nm in the three arms (J_first 70 nm); at +1e-3: 91.3, 91.3, 92.5 nm; at -1e-3:
  101.3, 102.5, 101.3 nm. The three curves of lost fraction against J_x coincide at delta 0.
  Readings, as written. Second instrument: S0 J_half 96.2 nm, 1.05 times the 91 nm of the bunch runs,
  within 20 %: the boundary of the runs is the 4d dynamic aperture, found by plain xtrack without
  radiation and without synchrotron motion; b3 out. Slicing: T0 / S0 = 1.00: b2 out. Q' setting: T2 / T0 =
  1.00: b4 out. b1 holds: the limit belongs to the lattice as stored.
  Reported: the boundary depends on the betatron phase: first loss at 70 nm, half at 96 nm, and one
  phase in 16 is kept up to 180 nm (lost fraction 15 of 16 from 135 nm). With delta it moves by 5 % per
  1e-3 (lower for positive delta).
  Not shown: the cause inside the lattice (which nonlinear elements, which resonance); the limit beyond
  100 turns, with errors, or with synchrotron motion at large delta; whether the lattice designers
  quote the same dynamic aperture (no reference read).
  Fix, to propose: nothing is wrong in the run code here. The map has no such limit, so its states
  above about 70 nm of horizontal action are not states the lattice can hold: a validity bound on the
  map results, or a loss model in the map, with its benchmark against these runs.
- V3b step 1 (design, before the runs; approved 2026-12-30): is the solver clean at low population?
  Reason: V3 (c) above; and at the base grid the natural sigma_delta (1.649e-4) spans 4.5 cells in delta
  (step 3.70e-5), 8.9 on the halved grid. V2g found the window mean at 1e11 to move by 17 % with the grid.
  Runs: 1, 2, 3 e10, tables T0.4 and T0.2, n_s 4, damping time 3811 turns (window relaxed: e-folds of the
  start spread 16 at turn 30000), grid halved in both directions (4608 x 1728), 61000 turns, start as V3:
  6 runs, about 34 h each on 16 cores (V2g: 33.5 h), CC htc, 8 GB, limit 5 days. Base-grid partners: the
  V3 runs at 3811 turns.
  Metric: sigma_delta over turns 30000 to 61000; excess = window mean / 1.6494e-4 - 1.
  Clean (condition for step 2), all six: sigma_delta finite at every turn of the window; at 1e10 and
  2e10, minimum of sigma_delta in the window at or above 0.98 of natural and minimum density above -1 %
  of the peak.
  Reading at 1e10 and 2e10, per case: grid artefact if the excess on the halved grid is below half of the
  base-grid excess; holds if within 20 % of it; else partial.
  Reported: window means and their ratio halved over base at 3e10 (bursting expected: no verdict, V2g
  limit of 17 %), the step between 2e10 and 3e10, T0.2 over T0.4.
  Step 2 (bracketing scan) only if clean, design after this reading. Limits: one solver, deterministic,
  one damping time.
  Submitted 2026-12-30 (CC htc, `v3b_<table>_ns4_n<1|2|3>_tau3811`): T0.4 1030166 to 1030168, T0.2
  1030169 to 1030171.

- Phase T, tracking (CC; 1e11 unless stated; NEG 150 nm with RF, BPM, bellows; seeds 1 to 3; metric: last
  2000 turns, d and seed noise e of sigma_delta and sigma_z, as the ladder):
  T1 Slices. sigma_w 0.2 mm: m 2.5 (1000 slices, new), 5 (821993 to 821995), 10 (849874 to 849876), 20
  (8000, new). sigma_w 0.1 mm: m 5 (4000, new), 10 (903531 to 903533). 9 new jobs. Pass: (a) the difference
  between successive m falls with m and is within e from m 5 to 10 at both sigma_w; (b) at equal m, the
  differences at 0.2 and 0.1 mm agree within e (error set by m alone). Reported: measured against M2 and M3.
  Failure of (b): no slicing rule in m alone.
  T2 Macroparticles. sigma_w 0.1 mm, m 10: N_mp 2.5e5 and 4e6 (new), 1e6 (903531 to 903533). 6 new jobs.
  Pass: sigma_delta and sigma_z at 4e6 equal 1e6 within e. Reported: onset shift against M4, the 2.5e5 trend.
  Failure: N_mp scales as 1 / sigma_w and the 0.1 mm cells of the wall matrix are rerun.
  T3 Window. 2.5e11, sigma_w 0.2 mm: margin 0.5 (821996 to 821998) against 1.5 (window x 2, slices x 2,
  same dz). 3 new jobs. Needs `submit_tmci.sh` to pass WAKE_MARGIN to the existing `--wake_margin`
  (approval first; new worktree, the running clones stay frozen). Pass: equal within e; else the 2.5e11
  results at margin 0.5 carry a window bias.
- Cost: 18 new jobs; 8000 slices about 36 h; 4e6 macroparticles sized from the elapsed time of 903531.
- After phase T, only on a pass: the slicing rule (slice width from the table spectrum, window-loss
  monitor, two-point check), written as a separate design.
- Second step, after T2: N_mp test near the threshold, to separate the two open rivals of study 2 (a
  noise-seeded burst against a real onset near 3e10).

Damper benchmark, map against lattice (2026-12-21, written before any run; user go 2026-12-21, in place of
the study 4 lattice check point, which is dropped). Study 4 keeps the damper.
- Question: does the damper damp the bunch centroid on the map as on the lattice? Not benchmarked so far
  (R-0019, "not validated").
- Expected: kick -g <px>, g = 1 - exp(-2 / 310); over the betatron phase the centroid amplitude damps in
  310 turns on both origins, whatever beta and alpha at the kick (map: inside the ChromaticFrame pair; lattice:
  at the line end).
- Runs (CC, `submit_tmci.sh`): 20 GeV fixed, 800 MHz table RF, CHROMA=1 (Q' 2, as study 4), SR with quantum
  excitation, wake, IBS and space charge off, matched bunch, JITTER_T=1 (1 sigma offset in x and y, normalised
  coordinates, ab26ab4e), 20000 particles, 2000 turns, MOMENTS=0, COMPUTE_TUNES=0. Origins map and lattice,
  damper on and off (off: decoherence alone), seeds 1 to 3: 12 jobs. Map 4 x 8, lattice 4 x 28.
- Metric: centroid amplitude in normalised coordinates, sqrt(X^2 + P^2) with X = x / sqrt(beta),
  P = (alpha x + beta px) / sqrt(beta) at the monitor (twiss of each origin), fitted A0 exp(-t / tau) over
  turns 0 to 1500 (centroid noise of 20000 particles: 0.7 % of sigma). tau per plane, origin, damper, seed;
  seed mean and standard error.
- Pass: damper on, tau map within 2 sqrt(var_map / 3 + var_lat / 3) of tau lattice, in x and y. Reported:
  tau against 310, and the damper-off decoherence on both origins.
- Runs (2026-12-22 reading): CC 676238 to 676258 (jp-4cb248). Completed: map d0 s2, s3; lattice d1 s1 to
  s3 (9 h 51 to 9 h 55). Failed at start, 2026-12-21 10:58 to 11:01, ENOSPC on `/pbs/throng` and the
  kernel build files lost with it: map d1 s1 to s3, map d0 s1, lattice d0 s2 (same minutes as 675821,
  study 3 wake test 0.4 mm at 1e11). Lattice d0 s1 exit 2 on one rank at turn 1900 of 2000 after
  11 h 39 (cause not in the logs); lattice d0 s3 cut at the 12 h limit. Pass test not computable: no
  map damper-on run. Rerun needed: map d1 s1 to s3 and d0 s1 (about 10 min each); lattice d0 s1 to s3
  at 16 h. After the run-state move to `/sps`.
- Reruns (2026-12-23): CC 790375 to 790381 (jp-3e1493, at ff8081f), all completed; lattice d0 11 h 57 to
  12 h 10. Reading: `v23_analysis/damper` (damper.py, damper.log, damper_20261223.png).
- Instrument: beta and alpha at the monitor are not in the output. First taken from the turn-0 dump: it holds
  the generated bunch, the same on both origins (damper_v1_dumptwiss.log). Used: the centroid ellipse of the
  damper-off run of the same origin and seed, turns 0 to 100: beta_x 77.8 m, beta_y 71.9 m, alpha 0.00 on
  both origins. tau changes by less than 0.1 turn between the two. Check: damped-cosine fit of mean_x, mean_y
  (as `bench_wake_ranks.py`), turns 0 to 1500.
- Result, damper on, seed mean and standard error: x map 201.3 +- 0.5, lattice 202.0 +- 0.7 turns, diff -0.7
  (limit 1.6); y map 235.2 +- 1.0, lattice 236.4 +- 1.1, diff -1.1 (limit 3.0). PASS. Check instrument: y
  passes; x diff +1.6 against a limit of 1.3 (0.8 %, opposite sign to the design instrument: the fit model
  difference is larger than the seed spread). Damper off: x map 530 +- 3, lattice 520 +- 2 turns; y map
  725 +- 4, lattice 731 +- 4.
- Against 310: the fitted tau combines damper and decoherence (Q' 2) and the curve is not one exponential
  (y has a knee near turn 500). 1 / tau_on - 1 / tau_off gives 327 turns in x and 349 in y, an estimate
  only since decoherence is not exponential.
- Finding: the lattice has a static horizontal centroid offset at the monitor, -4.5 um damper off and
  -3.3 um damper on (sigma_x 200 um, turns 1500 to 2000); the map has none, y has none on either origin.
  It sets the late x floor of the lattice (1.5 to 2 % of the start amplitude) and the fast swing of the
  normalised amplitude. Cause not established; candidate: the closed orbit from the SR energy sawtooth
  (taper off), absent from the map. The damper changes the static offset, so it acts on a DC component.
  Does not move tau over turns 0 to 1500.

Study 4 design, ramp with all collective effects (2026-12-18, written before any run; proposed, to approve).
The journal re-run (STATUS 0b, user 2026-10-26: both cycle designs as separate runs).
- Question: does the Z bunch go through each cycle at filling intensity with wake, IBS and damper on, and
  what does the wake add to the extraction emittances, sigma_delta and sigma_z over SR and IBS (study 1)?
- Physics: all wake columns, IBS (Nagaitsev, kick at minimum Hx), damper on, SR with quantum excitation,
  Q' 2 (CHROMA=1); space charge off (lattice only, frozen; the map refuses it); jitter off. Matched bunch.
- Runs: origin map, `cycle_Z_v261_hold4s` and `cycle_Z_overshoot_no_wigglers_v261c_hold4s`, seeds 1 to 3.
  N 2.5e10 (table filling) and 5e10: both are study 1 grid points, so the study 1 rerun (v23.9.2) gives the
  SR + IBS reference with the same cycle, N and seed. 2 x 2 x 3 = 12 jobs. Pilot first (one job, time).
- Depends on study 2: v22 put the 20 GeV microwave threshold near 2.5e10 to 3.5e10 (withdrawn). Particles,
  wake slices and the N grid wait for the study 2 convergence and threshold; if the threshold is below
  5e10, the grid is the filling point and one point above the threshold.
- To decide (user): a lattice check at one point as in study 1 (about 37 h of lattice per seed plus the
  wake); proposal: no, the step 7 rung 5 bounds (booster Z ramp with wake) cover the map on the V26.1 cycle;
  the overshoot cycle carries the study 1 limit.
- Metric: per seed, full / study 1 of emit_x, emit_y, sigma_delta, sigma_z, turn by turn; at extraction
  and along the hold, 3-seed mean and spread. Losses. Centroid growth fit (step 8) in x, y, z.
- Reading: a ratio within the step 7 bounds (1.33 %, 0.48 %, 0.24 %) is not resolved on the map.
- Success: curves and extraction values with seed spread for both cycles and both N.

Campaign beyond studies 1 to 4 (outline 2026-12-21, user direction of the same day: fix every known issue, redo
the past parameter studies on v23, then the updated impedance budget). Proposed; each study gets its own design
(question, grid, seeds, metric, success) before any run, as studies 1 to 4.
- Past studies to redo (inventory 2026-12-21: V22_PLAN.md, studies/*.yaml, v19 to v21 READMEs and notebooks,
  pyhdt_heb notebooks and the FCC Week 2024 / 2025 talks):
  - Beam-pipe radius scan (pyhdt_heb `inj90_scan_r`, resistive wall only, Cu 30 mm reference).
  - Momentum compaction scan (pyhdt_heb `inj90_scan_alpha`; PA31.0, PA31.3 and 90 degree injection optics).
  - Pipe material, copper against stainless steel (pyhdt_heb).
  - Impedance margin, wake x1 and x2 (pyhdt_heb; v22 WP3 / WP4 `--wake_scale` 1, 1.5, 2, never built).
  - Injected sigma_z and longitudinal emittance (pyhdt_heb mismatched beams; v19 longitudinal jitter).
  - Interplay of wake, IBS and jitter (v21 interplay matrix) and space charge (v21, lattice, frozen).
  The v19 to v21 xsuite runs carry KNOWN_ISSUES 9 to 12, 17, 20 and 39 (transverse wake x1000): none is
  reused. The pyhdt_heb runs are another code (PyHEADTAIL, resistive wall only): a reference, not a baseline.
- Inputs each needs, not in the repo:
  - Radius and material: per-component wakes against radius, from the impedance model
    (fcc_ee_booster_pywit_model; the resistive wall scales with radius, RF, BPM and bellows do not). The
    updated budget repository is awaited from the user (STATUS, Waiting on).
  - Momentum compaction: lattices or optics at other alpha_c (the map reads ALPHA_P and the optics of the
    lattice file). A map override of alpha_c alone would break the lattice consistency the step 7 bounds rely
    on: lattice files from the optics source, or the case is dropped.
  - Injected sigma_z / emittance: none (BUNCH, SIGMAZ, EMIT_SCALE exist).
- Order (proposal): studies 2 to 4 on the current budget, then the redo set on the same budget (comparable
  with v22 and pyhdt_heb), then the updated budget on the scans that set limits (microwave and TMCI thresholds,
  ramp at filling intensity). Each study reports its effect size against the step 7 bounds.
- Not studied before, candidates: chromaticity scan beyond Q' 0 / 2, damper gain, RF voltage, wigglers
  (`ramp_Z_overshoot_two_wigglers.pickle` present, unused).
- Decided (user, 2026-12-21):
  - No campaign run before every known issue is fixed. Designs are written now.
  - Updated budget: CERN GitLab acc-models/fcc/fcc-impedance, `heb_fccee/` (mirror of
    KeonHKim/fcc_ee_booster_pywit_model v26_2_1 at f674c4c; bare Cu and NEG/Cu walls, 30 mm, 0.4 mm wakes).
  - Optics: move to v26_2 for the updated-budget studies, recorded in each run's result metadata (optics
    version and file sha256).
  - RF frequency (corrected by the user the same day): the past simulations ran at 800 MHz, the old frequency
    for the reruns; 600 and 650 MHz are the new frequencies, which one depending on the mode. The v26_2 table
    gives 800 MHz in every mode: the mode to frequency assignment is asked.
  - Momentum compaction: a map parameter change (ALPHA_P), map runs only; replaces the lattice-file
    requirement above.
  - Radius: resistive wall only, scaled from the known wake at r_ref to r_pipe, longitudinal x (r_ref / r_pipe),
    transverse x (r_ref / r_pipe)^3 (pyhdt_heb `code/v23/functions_v3_6.py`, `wake_()`, r_ref 25 mm; there
    commented out). Not in xsuite_heb: to port, on the resistive-wall component only. Validity to show before
    use: these are the thick-wall long-range laws; the short-range wake (s below s0 = (2 b^2 / (Z0 sigma_c))^(1/3),
    44 um at 30 mm, Cu 58 MS/m) scales otherwise. Check: the scaled 30 mm wall against the wall computed at 25 and
    35 mm (IW2D or TLWall, as the budget), loss and kick factors at 4 mm.
  - ML4CollEffects (github SantiagoM1227/ML4CollEffects): a later step, kept aside.

## Q' = 2 test

Design (2026-12-11, written before any run; proposed, to approve). Step 9.6: at Q' = 2 the map r_y was 0.6 to
1.7 m above the lattice and its chromatic response r(Q' = 2) - r(Q' = 0) had the opposite sign (map +0.52 to
+0.73 m, lattice -0.19 to -0.40, DELPHI and Sacherer about -0.10), measured at de40478 (E4, E5). Since then:
map from the lattice start (e45a7b6), KI 28, KI 30 / 31, KI 35 (Montague terms, which act where delta
changes in the turn, as with the longitudinal wake), and the r' instrument (b939dd7). Rung 4 repeat at Q' = 0
passed in y.
- Question: at Q' = 2 (CHROMA=1, production), do map and lattice give the same dipolar wake tune shift in y?
- Runs: the e10 set at CHROMA=1 (new mode e11 in `submit_wake_beta_bench.sh`, same inputs: emittances x 0.01,
  50000 particles, 1024 turns, jitter 0.1, matched bunch): per origin WAKE=0 at 1e10, all columns and
  longitudinal only at 1e9, 5e9, 1e10, seeds 1 to 3: 21 map jobs (1 x 4, 1 h), 21 lattice jobs (4 x 28,
  4 h 30; rung 4 lattice 2 h 32 to 2 h 49). Cost about 21 x 2.75 h x 112 = 6500 lattice core-hours, map
  about 50. CRIANN. Smoke first (4 turns per origin, test partition).
- Instrument: wake-off drift below 2e-5 per plane and origin. x expected to fail (Q''x decoherence, E4,
  rung 4): x reported only.
- Pass (y): `bench_wake_beta.py --reference longitudinal`, |beta_eff lattice - beta_eff map| within 2
  combined seed std (fit over N through 0), as the rung 4 repeat.
- Reported: r' y per N and origin, map - lattice against h = 0.15 m; chromatic response r'(Q' = 2) -
  r'(Q' = 0) per origin against the rung 4 repeat runs (same seeds; e10 CRIANN 3453563-92, lattice e9
  3448476-87), with DELPHI and Sacherer (about -0.10 m) for reference; x.
- Reading: pass lifts the 9.6 limit, step 10 can run the map at Q' = 2 with the transverse wake. Fail: the
  map stays at Q' = 0 for transverse wake studies (9.6 as written), and the gap is reported with its size;
  more seeds only under the stopping rule.
- Submitted 2026-12-12 at c78cf7f (user go 2026-12-11; smoke 3474226-27 pass: Q' 1.99 / 1.99 on the run
  line, matched bunch, wake columns longitudinal, dipole_x, dipole_y, 50000 of 50000 alive): CRIANN
  3474474-515, jobping jp-72d9b6.
- Result 2026-12-12 (`q2/e11/`: bench_long.log, q2.log, q2.png): 42 of 42 completed, lattice 2 h 30 to 2 h 45.
  Instrument: y wake-off drift below 2e-5 on all six runs (max 0.57e-5); x over (17e-5 to 30e-5), as expected.
  `bench_wake_beta.py --reference longitudinal`: y beta_eff map 69.049 +- 0.024, lattice 69.001 +- 0.022 m,
  lattice - map -0.048 (limit 0.038): FAIL as written. Size: 0.07 % of beta_eff, below h = 0.15 m; at Q' = 0
  the same gap was -0.025. Per N, r' y map - lattice +0.222, +0.006, +0.056 m at 1e9, 5e9, 1e10, each inside
  its seed limit (1.057, 0.333, 0.096). Chromatic response r'(2) - r'(0) y at 1e10: map -0.155 +- 0.005,
  lattice -0.174 +- 0.011 m (DELPHI / Sacherer about -0.10): same sign on both origins, the 9.6 opposite sign
  is gone. x (reported): beta_eff lattice - map +0.310 (limit 0.815). Q' = 0 lattice files re-read from CC
  (`/sps/m4cast/FCCee/_results/results_criann/v23_20261207`). Analysis files: CRIANN
  `~/fccee/scratch/v23_analysis/q2/e11` (step 7 rungs in `../../step7`).
- Decision (user, 2026-12-12): fail accepted as written. Step 10 runs the map at Q' = 0 for transverse wake
  studies (9.6 limit kept); map at Q' = 2 with the transverse wake only as a new analysis with a stated
  effect size. No more seeds (stopping rule: no mechanism predicts a larger gap).
- Review 2026-12-13 (user request; three independent reviews, theory, code, measurement; `judges/`): a named
  mechanism predicts the gap, so the stopping-rule clause above no longer holds. The map keeps the optics at the
  wake kick fixed in delta (KNOWN_ISSUES 36): predicted lattice - map -0.051 m at both Q' (Q' part -0.0004 m).
  Reproduced with five tune estimators; no origin-dependent bias in the tune measurement (head-tail damping equal
  within 0.6 %, same spectra); Q'-dependent part -0.023 +- 0.018 m, not resolved; pooled offset -0.04 to -0.05 m. No
  defect acting only at Q' != 0 found in the code. Q''' (-0.0007 m), beta' x wake loss (below 0.005 m), detuning and
  bunch shape (below 0.005 m) too small. Bench note: a Q'-specific error is judged on the paired
  difference-in-differences; 2 x SE on 3 seeds false-fails about 10 % under the null. The fail decision stands.
  Fix A1 or record A2: user decision.
- Decision (user, 2026-12-14): fix A1.

## KNOWN_ISSUES 36 fix (A1)

Design (2026-12-14, written before any code or run; proposed, to approve).
- Change: a thin element `ChromaticFrame` (new, `_classes/map_chromatic.py` and `.h`, as `DispersionShift`)
  in a pair around the collective elements at the map line end (wake, damper): sign +1 before, -1 after. Per
  plane, on the betatron part (x - D delta, px - D' delta, D at the wake element on the map, zero where the map
  has none): u -> A(delta) A0^-1 u, A the normal-form matrix of `betatron_frame`, A0 at beta0, alpha0 of the map
  at the line end (`beta_end`), A(delta) at beta(delta), alpha(delta). Back with A0 A(delta)^-1, delta read again.
  zeta takes the term that makes the element symplectic in 6d (generating function of the delta-dependent
  linear map), so the pair is an exact inverse when delta and px are unchanged between them.
- beta(delta), alpha(delta): quartic polynomials in delta at the line end, from the same 4d twiss scan as
  `segment_chromaticity` (absolute delta, so the closed-orbit delta along the cycle is covered; the map keeps the
  injection optics along the cycle, as now). The `<beta> / beta_end` wake factor (step 6) stays.
- Scope: map runs with the transverse wake or the damper only; other map runs build no pair (bit-identical). Not
  applied at the IBS kick and the coupling noise (step 10 option 1: below 4e-4 of the heating, recorded in
  KNOWN_ISSUES 36). Left out and stated: the delta dependence of D at the wake element; the longitudinal wake
  changes delta between the pair (order 1e-6 per turn relative, first-order effect in the beta' derivative).
- Unit checks (laptop, before any cluster run): (1) pair without a collective element between: identity to
  1e-14 on a matched bunch at sigma_delta 1e-3; (2) 6d Jacobian of each element symplectic to 1e-12; (3) for
  delta in +-3e-3, the frame maps the map Courant-Snyder ellipse to the lattice one at the line end (twiss4d
  delta0) to the fit residual; (4) Q', Q'' and tunes of the map line unchanged (pair is identity in the turn
  without a kick); (5) no transverse wake: bit-identical to v23 HEAD on a 100-turn map run.
- Benchmark (CRIANN): the Q' = 2 test map runs again with the fix (e11 map half, 21 jobs, same seeds and inputs),
  against its lattice runs (3474474-515, lattice half, unchanged by the fix). Pass (y): the Q' = 2 test criterion
  as written, |beta_eff lattice - beta_eff map| within 2 combined seed std (`bench_wake_beta.py --reference
  longitudinal`). Prediction: map beta_eff y down by 0.051 m, lattice - map +0.003 m.
- Reported: the same at Q' = 0 (e10 map half again against lattice 3448476-87; prediction lattice - map +0.026 m),
  x on both, and the paired difference-in-differences of the review bench note.
- Reading: pass closes KNOWN_ISSUES 36 and lifts the Q' = 0 limit of step 10 for map transverse wake studies;
  tag v23.9.1 (tags v23.N follow the steps; v23.8 and v23.9 exist). Fail: the remaining gap is reported with its size and the map stays at Q' = 0 (decision 2026-12-12).
  Cost: map runs only, about 100 core-hours.
- Unit checks 2026-12-14 (booster Z, CHROMA 1; CRIANN `~/fccee/scratch/v23_analysis/a1`: unit_checks.py, .log,
  .png, check 5 logs): (1) pair identity, max 1e-19: PASS. (2) FAIL as written: max |J^T S J - S| falls as
  1/step (finite-difference rounding), best 6.8e-12 (sign +1) and 6.5e-12 (sign -1) over steps x0.1 to x1000; the
  exactly symplectic DispersionShift on the same instrument gives 4.2e-11 at best, so 1e-12 sat below the instrument floor.
  A wrong zeta sign would leave about 1e-3. Reading (change after the result, user go 2026-12-15): symplectic to
  the instrument floor. (3) invariant error 1.9e-6 (x), 4.6e-8 (y), within 2 x the fit residual (1.9e-6,
  5.1e-8): PASS. Lattice beta(delta) / beta0 - 1 over +-2e-3: x -2.1 % to +0.8 %, y -0.65 % to +0.09 %.
  (4) map ring Q, Q', Q'' with and without the pair equal to 1e-9: PASS. (5) map, no wake, 100 turns, seed 1:
  27 of 27 datasets of bunch, phase_space, moments, turn bit-identical to 426995b: PASS. Map smoke with all wake
  columns at 1e10: pair built, 100 turns, 2000 of 2000 alive.
- Benchmark submitted 2026-12-15 at 4d423b6: mode a1 in `submit_wake_beta_bench.sh` (e11 and e10 map runs, 42 jobs), CRIANN 3517069 to 3517110, jobping jp-866c03.
- Result 2026-12-15 (CRIANN `~/fccee/scratch/v23_analysis/a1`: bench_q2.log, bench_q0.log, q2_a1.log, plot/q2.png;
  42 of 42 completed, 15 to 17 min): y beta_eff map 69.007 +- 0.024, lattice 69.001 +- 0.022 m at Q' = 2, lattice - map
  -0.006 (limit 0.037): PASS as written. Q' = 0 (reported): map 69.189 +- 0.027, lattice 69.205 +- 0.019, +0.016
  (limit 0.038). The map moved -0.042 / -0.041 m against -0.051 predicted. x (reported): +0.399 (limit 0.815), +0.349
  (limit 0.693). Q'-dependent part (difference-in-differences) -0.022 m, as before the fix (-0.023): the fix acts at
  both Q' alike, as designed. Q' = 0 lattice files: slim copies (inputs, bunch, turn) of the CC runs 3448476-87 in
  `a1/q0lat_cc`. Journal R-0025. Approval and tag: user.
- Approved by the user 2026-12-15: tag v23.9.1 on 4d423b6. KNOWN_ISSUES 36 closed. Q' of the study 2 map runs to
  decide again (user, 2026-12-15).

## KNOWN_ISSUES 3 and the rest of 21 (2026-12-21)

User request 2026-12-21: fix the remaining known issues, test, approve. Tests written before running (laptop,
4 ranks, HEAD a97adda in a worktree against the working tree; `CC v23_analysis/ki21_fixes`).
- 3: no default cycle (it was the PA31 file); a ramp run without `--ramp_file` is refused in `_set_defaults`;
  `submit_ramp.sh` requires `RAMP_FILE` and takes the turn count from the file. T2: ramp run without a file
  stops with the refusal. PASS.
- 21, 800 MHz reference wake 1 %: `rf_scaling.component` zeroed the 200 mm point (component grids end at
  199.9975 mm); last step extrapolated, the five `wake_scaled` tables rewritten (8.9e-7 of the peak from the
  upstream total; other rows change in the last digit), `wake_table.BETA_AVG` keys updated. T1 (800 MHz, N 3e10,
  map, 1e5 particles, 300 turns, seed 1; pass: differences at roundoff): the 15 bunch datasets bit-identical,
  wake sha256 a4a83a7f against 489cf70b. PASS.
- 21, cycle energy: total energy, given to xtrack as kinetic (reference 511 keV high). T3 (map ramp, SR only,
  `cycle_Z_v261_hold4s`, 2e4 particles, 300 turns, seed 1; expected: second moments within 1e-4): second
  moments 2e-5 to 5e-5, PASS as written. Not foreseen in the design: the centroid. HEAD oscillates in z at
  128 um (3 % of sigma_z), the fix at 40 um; 101 um predicted from the offset. The 40 um left is the bunch
  starting 31.6 um off the fixed point, in both (open, not studied). Every ramp run had it; study 1 is wake
  off and its ratios are not moved at that level. t3_ramp_energy_20261221.png.
- 21, `NORM_EMITTANCE_Y_EXTRACTION`: not read by the code; upstream value, report to the table authors on
  the user's go. PA31 V[0] 9 %: PA31 file only, no default now.
- 39 recorded (transverse wake x1000 on v19 to v21 before 6dbc0828).
- Approved by the user 2026-12-21.

## Decisions and open questions

- IBS kick point: minimum Hx (2026-11-10).
- Vertical emittance: `COUPLING` of the parameter table, no floor (2026-11-10).
- Step 9 scope: all map omissions of issue 20 (2026-11-10).
- Open, step 2: lattice coupling by a skew-quadrupole knob matched to `COUPLING` (Twiss then gives
  eq_gemitt_y; closer to the machine) or by a vertical noise element at the kick point (same model as the
  map). To decide at step 2 from a cheap comparison of the two on the SR-only cycle.
  Decided at step 2: the vertical noise element at the kick point (70a9c0cc, KNOWN_ISSUES 17).
- Seeded IBS kicks (2026-11-11): subclass of the two xfields kick classes, `track` drawing from a
  per-rank `Generator` from the run seed, state in the checkpoint; upstream xfields issue or PR for an
  `rng` argument; the subclass goes when a pin bump brings it.
- Step 1 benchmark spec approved 2026-11-11.
- Step 1 design (2026-11-11): output file closed between writes, turns appended at each checkpoint on
  a copy renamed into place, so no `h5clear` in or out of the image; `output_live.h5` dropped; resume
  refused on a completed run or a different rank count, code commit, environment or input file.
- Step 1 passed (journal R-0011) and approved 2026-11-12: tag `v23.1`.
- Step 2 passed (journal R-0012) and approved 2026-11-17: tag `v23.2`.
- Step 3 passed (journal R-0013) and approved 2026-11-19: tag `v23.3`.
- Step 7 passed (journal R-0019) and closed 2026-12-11 with the scope above (rung 5, unresolved at 0.1 %):
  tag `v23.7`. Q' = 2 test (step 9.6) failed in y by 0.048 m (limit 0.038), 2026-12-12: the map
  stays at Q' = 0 for transverse wake studies in step 10. Superseded 2026-12-15: cause KNOWN_ISSUES 36,
  fixed in v23.9.1 (R-0025); the map runs the transverse wake at Q' = 0 and 2.
- <beta> normalisation of the wake table: settled at source for step 6 (2026-11-20, step 6 source
  check); the question to K.H. Kim stays open (and the bellows subtraction).

## References

Checked 2026-12-15 on INSPIRE and Crossref (existence, authors, ids). Content of each was not re-read.
- M. Sands, The Physics of Electron Storage Rings: An Introduction, SLAC-R-121 (1970); INSPIRE lists it
  under Conf. Proc. C 6906161, p. 257 (1969 school). No DOI.
- G. Strang, On the Construction and Comparison of Difference Schemes, SIAM J. Numer. Anal. 5 (1968)
  506-517, doi:10.1137/0705041.
- A. W. Chao, Evaluation of Beam Distribution Parameters in an Electron Storage Ring, J. Appl. Phys. 50
  (1979) 595, doi:10.1063/1.326070 (SLAC-PUB-2143).
- K. Ohmi, K. Hirata, K. Oide, From the beam-envelope matrix to synchrotron-radiation integrals, Phys.
  Rev. E 49 (1994) 751-765, doi:10.1103/PhysRevE.49.751.
- G. Iadarola et al., Xsuite: An Integrated Beam Physics Simulation Framework, HB2023, JACoW (2024),
  doi:10.18429/JACoW-HB2023-TUA2I1.
- K. Yokoya, Resistive wall impedance of beam pipes of general cross-section, Part. Accel. 41 (1993) 221
  (KEK preprint 93-196). No DOI.

Read in the source 2026-12-30 (study 3, issue 47 and A120):
- A. Bogomyagkov, E. Levichev, S. Sinyatkin, S. Glukhov, Dynamic aperture limitation in e+e- colliders
  due to synchrotron radiation in quadrupoles, arXiv:1811.04554v1 (2018); published as Phys. Rev.
  Accel. Beams 22, 021001 (2019), doi:10.1103/PhysRevAccelBeams.22.021001 (Crossref, 2026-12-31).
- F. Barbarin, F. C. Iselin, J. M. Jowett, Particle Dynamics in LEP at Very High Energy, Proc. EPAC 1994,
  p. 193-195 (JACoW, e94/PDF/EPAC1994_0193.PDF). No DOI.
