# Plan: modular, memory-efficient turn-by-turn monitor

Status: **deferred** — implement only AFTER the corrected ramp + TMCI production
simulations have completed. This file is the agreed design to work from.

## Motivation
`xt.ParticlesMonitor` records the **full Particles state every turn — 34 fields ×
8 B ≈ 272 B per (particle×turn)**. We use only 6. At chunk_size=100, 1M particles /
4 ranks the monitor is ~29 GB/node → OOMs the heaviest config (wake+IBS+both jitters)
and caps chunk for tune-on TMCI. ~82% of monitor memory is never read.

- 6 used: `x, px, y, py, zeta, delta`
- 28 unused: redundant momenta (`ptau, pzeta, rpp, rvv, ax, ay, kin_*`), per-particle
  reference state (`beta0, gamma0, p0c, chi, charge_ratio`), identity/bookkeeping
  (`particle_id, parent_particle_id, pdg_id, at_element, at_turn, state, s, weight`),
  spin (`spin_x, spin_y, spin_z`), `anomalous_magnetic_moment`.

## Hard requirements (from user)
1. **Modular**: configurable recorded-field set. Default = the 6 canonical coords.
   TMCI needs momenta (px, py for emittance; x,y,zeta for moments) — do NOT drop them.
2. **Output HDF5 structure unchanged**: same groups/datasets (bunch: mean_*/sigma_*/
   emit_*/emit_s; tunes: qx,qy; moments: mom_x,mom_y; phase_space: 6 coords). Downstream
   analysis notebooks must keep working with zero changes.
3. **Energy-dependent reference params recorded per-turn ONLY when the energy changes**
   (ramp): store the varying ref quantities (gamma0/beta0/p0c) per-turn during the ramp;
   store a single constant when energy is fixed (TMCI @ 20 GeV, interplay).

## Design

### Component 1 — configurable coordinate capture
- New attribute `self.monitor_vars` (config/CLI), default
  `('x','px','y','py','zeta','delta')`. Scenarios may request a subset.
- Two candidate mechanisms (decide at implementation):
  - **(A) Custom lightweight monitor** — an xobject element recording only `monitor_vars`.
    Least change to the chunk loop; keeps track() fast. Cost: write/validate a custom
    xtrack element; must handle CPU context + the partial-chunk span (already fixed for
    the std monitor).
  - **(B) On-the-fly accumulation (preferred)** — no big monitor. Each turn (custom
    end-of-line element, or per-turn track block) accumulate directly:
      * moment sums Σu, Σu², Σu·u' over ALL particles (→ exact sigma/emit, the einsum
        machinery we already use in `_combine_statistics`),
      * TMCI cross-moments mom_x[k]=⟨x·z_c^k⟩, mom_y[k] (only when compute_moments),
      * append turn-by-turn x,y for the ~1000-particle TUNE SAMPLE only.
    Memory collapses to ~baseline (only the small tune-sample arrays survive). Also
    removes the partial-chunk-reshape edge case entirely (no chunk-wide buffer).
    Cost: track-loop refactor; per-turn Python overhead (~seconds/run) unless done as a
    compiled element.

### Component 2 — energy/reference parameters
- The energy-dependent scalars are particle-independent and change only when the
  EnergyProgram updates the reference. Record `gamma0` (and beta0/p0c if needed) per-turn
  **iff `self.ramp`**, else store one constant.
- USE per-turn gamma where it matters: **`emit_nx = emit_geom · (βγ)(turn)`**. The current
  code multiplies by the fixed *injection* `self.gamma`, so normalized emittance during
  the ramp is currently computed with the wrong gamma — fixing this is a side-benefit.
  (Flag at implementation: confirm against the cycle's expected normalized-emittance curve.)

### Component 3 — statistics
- `_compute_statistics` consumes the captured coords identically (einsum reductions
  already in place). Only the data SOURCE changes, not the math.

### Component 4 — output schema preserved
- Keep all existing datasets exactly. The per-turn gamma (ramp) is used internally for
  emit_nx; if it must be stored, extend `inputs` WITHOUT removing/renaming anything
  (decide: internal-only vs an additive optional dataset that readers ignore). Do NOT
  change bunch/tunes/moments/phase_space shapes or names.

## Validation (reuse existing harness)
1. Old-monitor vs new-monitor on one config → identical bunch/tunes/moments to machine
   precision (EXCEPT emit_nx during ramp, which should change to the *correct* per-turn-
   gamma value — verify against cycle expectation).
2. Deterministic serial(-n1) vs MPI(-n4) comparison (submit_mpicmp.sh) still matches.
3. Memory: chunk=100 monitor ~5 GB/node; j11 fits with margin; chunk≥200 viable for TMCI.

## Sequencing
Implement after: corrected ramp jobs (chunk=100, j11 @ chunk=50) AND corrected TMCI
runs complete. Then iterate behind the validation harness above before any production use.
