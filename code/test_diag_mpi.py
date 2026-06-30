"""
Minimal MPI diagnostic: 1 chunk (10 turns), no lattice loading.
Checks what sigma_z _compute_statistics gives vs the phase-space std.
Run as: mpirun -n 4 python3 test_diag_mpi.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '_classes'))

from mpi4py import MPI
import numpy as np
import xtrack as xt

COMM  = MPI.COMM_WORLD
rank  = COMM.Get_rank()
size  = COMM.Get_size()

N_TURNS = 10
N_PART  = 100_000   # total across all ranks

# Injection parameters (Z mode)
SIGMAZ   = 0.004    # m  (4 mm)
SIGMAE   = 0.001    # relative
NEMITT_X = 20e-6    # m·rad  (20 µm)
NEMITT_Y = 2e-6
P0C      = 20e9     # eV/c at injection
MASS0    = 0.511e6  # eV (electron)
import xpart as xp
particle_ref = xp.Particles(p0c=P0C, mass0=MASS0)
gamma0 = float(particle_ref.gamma0[0])
beta0  = float(particle_ref.beta0[0])
EX = NEMITT_X / gamma0
EY = NEMITT_Y / gamma0
BETX, BETY = 100.0, 10.0   # representative beta functions

if rank == 0:
    print(f"\n=== test_diag_mpi: {size} ranks, {N_PART} particles, {N_TURNS} turns ===", flush=True)
    print(f"Injection: sigmaz={SIGMAZ*1e3:.2f}mm  sigmae={SIGMAE:.4e}  nemitt_x={NEMITT_X*1e6:.1f}µm", flush=True)

# ----------- Generate ALL particles on every rank (same seed) ----------------
rng = np.random.default_rng(seed=42)
zeta  = rng.normal(0, SIGMAZ,            N_PART)
delta = rng.normal(0, SIGMAE,            N_PART)
x     = rng.normal(0, np.sqrt(EX*BETX), N_PART)
px    = rng.normal(0, np.sqrt(EX/BETX), N_PART)
y     = rng.normal(0, np.sqrt(EY*BETY), N_PART)
py    = rng.normal(0, np.sqrt(EY/BETY), N_PART)

particles_all = xt.Particles(
    p0c=P0C, mass0=MASS0,
    x=x, px=px, y=y, py=py, zeta=zeta, delta=delta,
    particle_id=np.arange(N_PART)
)
if rank == 0:
    print(f"Full bunch: std(zeta)={np.std(particles_all.zeta)*1e3:.4f}mm  n={N_PART}", flush=True)

# ----------- Build a minimal LineSegmentMap -----------------------------------
QX, QY, QS = 0.28, 0.31, 0.00213
line_map = xt.LineSegmentMap(
    length=1.0,
    qx=QX, qy=QY, qs=QS,
    bets=0.0087,
    alphac=0.0,
    betx=BETX, bety=BETY,
    particle_on_co=particle_ref.copy()
)
line_map.build_tracker()

# ----------- Split across MPI ranks ------------------------------------------
p_per_rank = N_PART // size
i_start    = rank * p_per_rank
i_end      = N_PART if rank == size - 1 else (rank + 1) * p_per_rank

mask            = (particles_all.particle_id >= i_start) & (particles_all.particle_id < i_end)
particles_local = particles_all.filter(mask)
n_local         = particles_local._num_active_particles

print(f"[Rank {rank}] n_local={n_local}  std(zeta_local)={np.std(particles_local.zeta)*1e3:.4f}mm", flush=True)
COMM.Barrier()

# ----------- Create monitor and track ----------------------------------------
monitor = xt.ParticlesMonitor(
    start_at_turn=0,
    stop_at_turn=N_TURNS,
    num_particles=n_local
)

line_map.track(particles_local, num_turns=N_TURNS, turn_by_turn_monitor=monitor)

mz = np.array(monitor.zeta[:, :N_TURNS])
print(f"[Rank {rank}] monitor.zeta.shape={mz.shape}  std(mz[:,0])={np.std(mz[:,0])*1e3:.4f}mm", flush=True)
COMM.Barrier()

# ----------- Gather and combine ----------------------------------------------
sz_local = float(np.std(mz[:, 0]))
all_sz   = COMM.gather(sz_local, root=0)

if rank == 0:
    print(f"\n[COMBINE] sigma_z from each rank (mm): {[f'{v*1e3:.4f}' for v in all_sz]}", flush=True)
    print(f"[COMBINE] mean = {np.mean(all_sz)*1e3:.4f}mm  (expected ~{SIGMAZ*1e3:.1f}mm)", flush=True)
    # Also check the subsample (mimicking phase-space snapshot)
    n_sub = 5000
    ps_idx = np.round(np.linspace(0, n_local-1, n_sub)).astype(int)
    ps_zeta = mz[ps_idx, 0]
    print(f"[COMBINE] subsample std(zeta[0]) = {np.std(ps_zeta)*1e3:.4f}mm", flush=True)
    print(f"\n=== DONE ===", flush=True)
