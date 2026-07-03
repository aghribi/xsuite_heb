"""Self-contained reproducer for the interplay IBS/wake segfault — NO external files.

Rebuilds the production sequence from utilities62 (_set_bunch → _set_wake →
_set_ibs → chunked _track) on a synthetic FODO ring + LineSegmentMap, with each
suspect ingredient as a knob:

  --wake 0/1               synthetic in-memory wake table, MPI pipeline, appended
                           to the map line via discard_tracker+append+build
                           (production order: wake BEFORE ibs)
  --radiation-toggle 0/1   configure_radiation(None) ... ('quantum') around IBS
  --map-append 0/1         discard_tracker + append IBS kick + rebuild on map line
  --retwiss 0/1            twiss before the sequence (live tracker like prod)
  --track-chunks N         chunked tracking on the map line afterwards
  --particles N            TOTAL macroparticles (split across ranks like prod)
  --repeats N              repeat the whole sequence N times in-process

Run under mpirun (bare python corrupts via UCX hooks — known artifact):
  mpirun -n 4 python logs/_ibs_repro.py --wake 1 ...   # production-like
  mpirun -n 1 python logs/_ibs_repro.py --wake 0 ...   # minimal
Communicators are attached to wake/kick when world size > 1 (as production).
Exit 0 = clean, 139 = segfault (what we hunt).
"""
import argparse
import faulthandler
import os
import sys

faulthandler.enable()

_BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), f'_build_{os.getpid()}')
os.makedirs(_BUILD, exist_ok=True)
import atexit, shutil
atexit.register(lambda: shutil.rmtree(_BUILD, ignore_errors=True))
import cffi
_orig = cffi.FFI.compile
cffi.FFI.compile = lambda self, tmpdir='.', target=None, verbose=False, debug=None: \
    _orig(self, tmpdir=_BUILD, target=target, verbose=verbose, debug=debug)

import numpy as np
import pandas as pd
from mpi4py import MPI
import xtrack as xt
import xpart as xp
import xfields as xf
import xwakes as xw

comm = MPI.COMM_WORLD
rank, size = comm.Get_rank(), comm.Get_size()

p = argparse.ArgumentParser()
p.add_argument('--stackdump', type=float, default=0,
               help='faulthandler.dump_traceback_later interval in s (0=off) — '
                    'the FCC_STACKDUMP watchdog suspected of causing the segfaults')
p.add_argument('--wake', type=int, default=1)
p.add_argument('--radiation-toggle', type=int, default=1)
p.add_argument('--map-append', type=int, default=1)
p.add_argument('--retwiss', type=int, default=1)
p.add_argument('--track-chunks', type=int, default=5)
p.add_argument('--particles', type=int, default=100000)
p.add_argument('--repeats', type=int, default=1)
p.add_argument('--cells', type=int, default=100)
p.add_argument('--n-slices-wake', type=int, default=500)
args = p.parse_args()
if rank == 0:
    print(f"repro knobs: {vars(args)} | mpi size={size}", flush=True)
if args.stackdump > 0:
    faulthandler.dump_traceback_later(args.stackdump, repeat=True)


def build_fodo_ring(n_cells):
    """Small FODO ring with sextupoles, bends and one RF cavity — pure python."""
    env_elements = {}
    seq = []
    kq = 1 / (20.0 / (2 * np.sin(np.pi / 4) * 2) * 2.5)
    ang = 2 * np.pi / (2 * n_cells)
    for i in range(n_cells):
        env_elements[f'qf{i}'] = xt.Quadrupole(k1=kq, length=2.5)
        env_elements[f'sf{i}'] = xt.Sextupole(k2=0.02, length=0.3)
        env_elements[f'b1{i}'] = xt.Bend(angle=ang, length=6.0)
        env_elements[f'qd{i}'] = xt.Quadrupole(k1=-kq, length=2.5)
        env_elements[f'sd{i}'] = xt.Sextupole(k2=-0.04, length=0.3)
        env_elements[f'b2{i}'] = xt.Bend(angle=ang, length=6.0)
        seq += [f'qf{i}', f'sf{i}', f'b1{i}', f'qd{i}', f'sd{i}', f'b2{i}']
    env_elements['cav'] = xt.Cavity(voltage=60e6, frequency=400e6, lag=180)
    seq.append('cav')
    line = xt.Line(elements=env_elements, element_names=seq)
    line.particle_ref = xt.Particles(p0c=20e9, mass0=xt.ELECTRON_MASS_EV, q0=1)
    return line


def synthetic_wake_table():
    """Resistive-wall-like decaying wake, built in memory (no file)."""
    t = np.linspace(1e-13, 5e-9, 400)
    wl = 1e12 * np.exp(-t / 5e-10)                    # longitudinal, V/pC-ish scale
    wd = 1e13 * np.sqrt(t / t[-1]) * np.exp(-t / 1e-9)  # transverse dipolar
    return pd.DataFrame({'time': t, 'longitudinal': wl,
                         'dipole_x': wd, 'dipole_y': wd})


for rep in range(args.repeats):
    if rank == 0:
        print(f"--- repeat {rep} ---", flush=True)
    line = build_fodo_ring(args.cells)
    line.build_tracker()

    tw = line.twiss() if args.retwiss else line.twiss()
    if rank == 0:
        print(f"twiss ok qx={tw.qx:.4f} qy={tw.qy:.4f} qs={tw.qs:.5f}", flush=True)

    # map line, as production _set_map (LineSegmentMap)
    line_map = xt.Line(elements=[xt.LineSegmentMap(
        qx=tw.qx, qy=tw.qy, qs=tw.qs,
        betx=tw.betx[0], bety=tw.bety[0], bets=tw.bets0,
        length=line.get_length())])
    line_map.particle_ref = line.particle_ref.copy()
    line_map.build_tracker()

    # ===== _set_bunch: identical bunch on all ranks (seeded), like production =====
    np.random.seed(12345)
    particles = xp.generate_matched_gaussian_bunch(
        line=line, num_particles=args.particles,
        nemitt_x=2e-5, nemitt_y=2e-6, sigma_z=4e-3, total_intensity_particles=1e10)

    # ===== _set_wake: synthetic table, MPI communicator, map-line surgery =====
    if args.wake:
        wake_df = synthetic_wake_table() if rank == 0 else None
        wake_df = comm.bcast(wake_df, root=0)
        wf_xw = xw.WakeFromTable(wake_df, ["longitudinal", "dipole_x", "dipole_y"])
        if size > 1:
            wf_xw.communicator = comm
        zeta = particles.zeta
        wf_xw.configure_for_tracking(
            zeta_range=(np.min(zeta), np.max(zeta)),
            num_slices=args.n_slices_wake,
        )
        line_map.discard_tracker()
        line_map.append_element(wf_xw, 'wake_field')
        line_map.build_tracker()
        if rank == 0:
            print(f"wake configured ({args.n_slices_wake} slices, comm={size>1})", flush=True)

    # ===== the exact _set_ibs sequence =====
    line.build_tracker()                              # utilities62:1812
    ibs_kick = xf.IBSAnalyticalKick(formalism='nagaitsev', num_slices=50)
    if size > 1:
        ibs_kick.communicator = comm                  # production MPI attachment
    if args.radiation_toggle:
        line.configure_radiation(model=None)          # :1827
    line.configure_intrabeam_scattering(              # :1828 (crash site B)
        element=ibs_kick, name='ibskick', index=1, update_every=1)
    if args.radiation_toggle:
        line.configure_radiation(model='quantum')     # :1835

    if args.map_append:
        ibs_kick_map = xf.IBSAnalyticalKick(formalism='nagaitsev', num_slices=50)
        if size > 1:
            ibs_kick_map.communicator = comm
        line_map.discard_tracker()                    # :1854 (2nd surgery w/ live wake!)
        line_map.append_element(ibs_kick_map, 'ibskick_map')
        line_map.particle_ref = line.particle_ref.copy()
        line_map.build_tracker()                      # :1860 (crash site A class)
        try:
            line_map.configure_tracker()              # :1872
            if not hasattr(line_map, 'xt_rng'):
                line_map.build_kernels()              # :1874
        except Exception as e:
            if rank == 0:
                print(f"RNG note: {e}", flush=True)
    if rank == 0:
        print("ibs sequence done", flush=True)

    # ===== chunked tracking like _track (rank-local particle slice) =====
    if args.track_chunks:
        p_per_rank = args.particles // size
        i_start = rank * p_per_rank
        i_end = args.particles if rank == size - 1 else (rank + 1) * p_per_rank
        mask = (particles.particle_id >= i_start) & (particles.particle_id < i_end)
        particles_local = particles.filter(mask)
        mon = xt.ParticlesMonitor(start_at_turn=0, stop_at_turn=100,
                                  particle_id_range=(i_start, i_end))
        for c in range(args.track_chunks):
            mon.start_at_turn = c * 100
            mon.stop_at_turn = (c + 1) * 100
            line_map.track(particles_local, num_turns=100, turn_by_turn_monitor=mon,
                           with_progress=False)
            if rank == 0:
                print(f"chunk {c} tracked, alive={particles_local._num_active_particles}",
                      flush=True)

comm.Barrier()
if rank == 0:
    print("REPRO SCRIPT COMPLETED CLEAN", flush=True)
os._exit(0)
