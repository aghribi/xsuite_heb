"""IBS kicks on a small electron ring: energy of a ramp, MPI bunch.

Needs xtrack, xfields, and PYTHONPATH=code. python
tests/test_ibs_kicks.py for the energy checks, mpiexec -n 4 python
tests/test_ibs_kicks.py for the MPI check (1 against 4 ranks).
"""
import os

import numpy as np
import xfields as xf
import xtrack as xt
from scipy.constants import c as clight

from _classes.ibs_kicks import AnalyticalKick, make_kick

ELECTRON = 0.51099895e6
E_LOW, E_HIGH = 20e9, 45.6e9
TOL = 1e-6    # Twiss at two energies differs by finite-difference noise


def ring(energy):
    """Thin FODO ring above transition, with a cavity."""
    n_cells, half_cell = 60, 25.0
    angle = np.pi / (2 * n_cells) * 2
    kq = 2.0 / half_cell * np.sin(0.41)    # off the integer
    els, names = [], []
    for i in range(n_cells):
        els += [xt.Multipole(knl=[0, kq]), xt.Drift(length=half_cell),
                xt.Multipole(knl=[angle], hxl=angle),
                xt.Multipole(knl=[0, -kq]), xt.Drift(length=half_cell),
                xt.Multipole(knl=[angle], hxl=angle)]
        names += [f"{s}{i}" for s in ("qf", "d1", "b1", "qd", "d2", "b2")]
    els.append(xt.Cavity(voltage=50e6, frequency=800e6, lag=180))
    names.append("rf")
    line = xt.Line(elements=els, element_names=names)
    line.particle_ref = xt.Particles(mass0=ELECTRON, q0=-1, energy0=energy)
    return line


def bunch(line, n=2000, sd=1e-3, sz=4e-3):
    """Gaussian bunch consistent with the optics at the ring start."""
    tw = line.twiss(method="4d")
    r = np.random.default_rng(1).standard_normal((6, n))
    delta = sd * r[4]
    ex, ey = 5e-10, 5e-11
    return line.build_particles(
        x=np.sqrt(ex * tw.betx[0]) * r[0] + tw.dx[0] * delta,
        px=(np.sqrt(ex / tw.betx[0]) * (r[1] - tw.alfx[0] * r[0])
            + tw.dpx[0] * delta),
        y=np.sqrt(ey * tw.bety[0]) * r[2],
        py=np.sqrt(ey / tw.bety[0]) * (r[3] - tw.alfy[0] * r[2]),
        zeta=sz * r[5], delta=delta, weight=2.5e10 / n,
    )


def stock(formalism):
    if formalism == "kinetic":
        return xf.IBSKineticKick(num_slices=50)
    return xf.IBSAnalyticalKick(formalism=formalism, num_slices=50)


def configured(energy, corrected, formalism="nagaitsev"):
    line = ring(energy)
    kick = (make_kick(formalism, 50, np.random.default_rng(0)) if corrected
            else stock(formalism))
    line.build_tracker()
    line.configure_intrabeam_scattering(
        element=kick, name="ibs", index=0, update_every=1)
    return line, kick


def coefficients(kick, p):
    if isinstance(kick, xf.IBSKineticKick):
        d, f = kick.compute_kinetic_coefficients(p)
        return np.array([*d.as_tuple(), *f.as_tuple()])
    return np.array(kick.compute_kick_coefficients(p).as_tuple())


def check_matches_twiss_at_energy(formalism):
    """Kick set at E_LOW, beam at E_HIGH, against one set at E_HIGH."""
    top_line, top_kick = configured(E_HIGH, False, formalism)
    p = bunch(top_line)
    reference = coefficients(top_kick, p)
    _, ramp_kick = configured(E_LOW, True, formalism)
    new = coefficients(ramp_kick, p)
    assert np.all(np.abs(new / reference - 1) < TOL), (new, reference)
    _, frozen_kick = configured(E_LOW, False, formalism)
    old = coefficients(frozen_kick, p)
    print(f"{formalism}: follows energy to {TOL}; frozen / correct = "
          f"{np.array2string(old / reference, precision=3)}")


def check_fixed_energy_unchanged():
    """No ramp: same coefficients as the stock kick to 1e-12."""
    line, kick = configured(E_LOW, True)
    p = bunch(line)
    _, stock_kick = configured(E_LOW, False)
    new, ref = coefficients(kick, p), coefficients(stock_kick, p)
    assert np.all(np.abs(new / ref - 1) < 1e-12), (new, ref)
    print("fixed energy: agrees with the stock kick to 1e-12")


def check_follows_energy_program():
    """The kick reads the energy of the turn, at most one behind."""
    line, kick = configured(E_LOW, True)
    t_rev = line.get_length() / clight
    n_ramp = 4000
    line.energy_program = xt.EnergyProgram(
        t_s=[0, n_ramp * t_rev], kinetic_energy0=[E_LOW, E_HIGH])
    p = bunch(line, 200, sd=1e-5, sz=1e-4)    # inside the small bucket
    line.enable_time_dependent_vars = True
    step = (E_HIGH - E_LOW) / n_ramp / ELECTRON
    for _ in range(50):
        line.track(p, num_turns=1)
    got = kick._twiss.gamma0
    bunch_gamma = float(p.gamma0[p.state > 0][0])
    assert abs(got - bunch_gamma) <= 1.01 * step, (got, bunch_gamma)
    assert got > E_LOW / ELECTRON + 40 * step
    print(f"energy programme: kick gamma0 {got:.1f}, bunch "
          f"{bunch_gamma:.1f}, injection {E_LOW / ELECTRON:.1f}")


def check_mpi_whole_bunch():
    """Bunch split over ranks: coefficients and line density of the
    full bunch to 1e-12 (KNOWN_ISSUES 38, benchmark 1)."""
    from mpi4py import MPI
    from xfields.ibs import _kicks

    from _classes.ibs_kicks import _whole_bunch
    line_density = _kicks.line_density
    comm = MPI.COMM_WORLD
    line, kick = configured(E_LOW, True)
    assert isinstance(kick, AnalyticalKick)
    kick.communicator = comm
    # D sigma_delta < sigma_x, as at the HEB kick
    p = bunch(line, 20000, sd=1e-4)
    _, stock_kick = configured(E_LOW, False)
    reference = coefficients(stock_kick, p)
    rho_ref = line_density(p, 50)
    per_rank = len(p.x) // comm.size
    ids = p.particle_id
    mine = (ids >= comm.rank * per_rank) & (ids < (comm.rank + 1) * per_rank)
    local = p.filter(mine)
    saved = local.weight.copy()
    new = coefficients(kick, local)
    assert np.array_equal(local.weight, saved)
    with _whole_bunch(comm):
        rho = _kicks.line_density(local, 50)
    # before the fix: the rank's own particles, intensity scaled
    scaled = local.copy()
    scaled.weight *= comm.size
    old = coefficients(stock_kick, scaled)
    rho_old = line_density(local, 50)
    on = reference > 0
    dev = comm.allreduce(np.abs(new[on] / reference[on] - 1).max(),
                         op=MPI.MAX)
    dev_rho = comm.allreduce(np.abs(rho / rho_ref[mine] - 1).max(),
                             op=MPI.MAX)
    old_dev = comm.allreduce(np.abs(old[on] / reference[on] - 1).max(),
                             op=MPI.MAX)
    old_rho = comm.allreduce(np.abs(rho_old / rho_ref[mine] - 1).max(),
                             op=MPI.MAX)
    if comm.rank == 0:
        print(f"MPI, {comm.size} ranks, {len(p.x)} particles, max "
              f"|ranks / one - 1| over ranks: coefficients {dev:.1e}, line "
              f"density {dev_rho:.1e}; before the fix {old_dev:.1e}, "
              f"{old_rho:.1e}")
    assert dev < 1e-12 and dev_rho < 1e-12, (dev, dev_rho)



if __name__ == "__main__":
    if "OMPI_COMM_WORLD_SIZE" in os.environ or "PMI_SIZE" in os.environ:
        check_mpi_whole_bunch()
    else:
        check_matches_twiss_at_energy("nagaitsev")
        check_matches_twiss_at_energy("kinetic")
        check_fixed_energy_unchanged()
        check_follows_energy_program()
