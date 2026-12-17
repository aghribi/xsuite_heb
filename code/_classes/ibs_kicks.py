"""IBS kicks for MPI tracking and energy ramps.

Two corrections to the xfields kicks. xfields takes the intensity, the
moments behind the coefficients and the binned line density from the
particles of the calling rank: with the bunch split over MPI ranks, the
intensity is N / (number of ranks) and the moments and the line density
depend on the particle count per rank (KNOWN_ISSUES 38). Here they come
from the bunch on all ranks. xfields also computes one Twiss table when
the kick is configured and reads gamma0, beta0 and T_rev0 from it at
every turn, so on a ramp they stay at the injection values. The optics
does not depend on the energy.

xfields 0.25.8 draws the random kicks from an unseeded default_rng()
at every call, so the kicks here draw from a Generator of the run
(xfields issue 234).

The growth rates already hold the betatron heating from momentum
changes through the dispersion of the whole ring. xfields kicks delta
at the kick element and so heats again by Hx <d(delta)^2> / 2 there.
The kicks here move x, px, y, py with the dispersion of the element,
so the delta kick leaves the betatron coordinates unchanged (xfields
issue 233).
"""
from contextlib import contextmanager

import numpy as np
import xfields as xf
from scipy.constants import c
from xfields.ibs import _kicks


class _Bunch:
    """The xfields.ibs helpers that read particles, over all ranks."""

    def __init__(self, communicator):
        self.comm = communicator

    def _sum(self, value):
        return self.comm.allreduce(float(value))

    def _mean(self, a):
        return self._sum(a.sum()) / self.comm.allreduce(a.size)

    def _std(self, a):
        m = self._mean(a)
        return float(np.sqrt(self._mean((a - m) ** 2)))

    @staticmethod
    def _alive(p, u, d=0.0):
        alive = p.state > 0
        return getattr(p, u)[alive] - d * p.delta[alive]

    def _beam_intensity(self, p):
        return self._sum(p.weight[p.state > 0].sum())

    def _bunch_length(self, p):
        return self._std(self._alive(p, "zeta"))

    def _sigma_delta(self, p):
        return self._std(self._alive(p, "delta"))

    def _sigma_x(self, p):
        return self._std(self._alive(p, "x"))

    def _sigma_y(self, p):
        return self._std(self._alive(p, "y"))

    def _gemitt_x(self, p, betx, dx):
        return float((self._sigma_x(p) ** 2
                      - (dx * self._sigma_delta(p)) ** 2) / betx)

    def _gemitt_y(self, p, bety, dy):
        return float((self._sigma_y(p) ** 2
                      - (dy * self._sigma_delta(p)) ** 2) / bety)

    def _sigma_px(self, p, dpx=0):
        return self._std(self._alive(p, "px", dpx))

    def _sigma_py(self, p, dpy=0):
        return self._std(self._alive(p, "py", dpy))

    def _mean_px(self, p, dpx=0):
        return self._mean(self._alive(p, "px", dpx))

    def _mean_py(self, p, dpy=0):
        return self._mean(self._alive(p, "py", dpy))

    def line_density(self, p, num_slices):
        """xfields line_density with the cuts and the histogram of
        the bunch on all ranks."""
        from mpi4py import MPI
        zeta = self._alive(p, "zeta")
        head = self.comm.allreduce(
            zeta.max() if zeta.size else -np.inf, op=MPI.MAX)
        tail = self.comm.allreduce(
            zeta.min() if zeta.size else np.inf, op=MPI.MIN)
        width = (head - tail) / num_slices
        edges = np.linspace(tail - 1e-7 * width, head + 1e-7 * width,
                            num=num_slices + 1, dtype=np.float64)
        counts = np.histogram(zeta, edges)[0].astype(np.float64)
        self.comm.Allreduce(MPI.IN_PLACE, counts, op=MPI.SUM)
        density = counts / np.diff(edges) / counts.sum()
        return np.interp(zeta, (edges[:-1] + edges[1:]) / 2, density)


@contextmanager
def _whole_bunch(communicator):
    """Give the xfields kicks the moments and line density of the bunch
    on all ranks while the block runs (nothing to do on one rank)."""
    if communicator is None or communicator.size == 1:
        yield
        return
    bunch = _Bunch(communicator)
    saved = {n: getattr(_kicks, n) for n in (
        "_beam_intensity", "_bunch_length", "_sigma_delta", "_sigma_x",
        "_sigma_y", "_gemitt_x", "_gemitt_y", "_sigma_px", "_sigma_py",
        "_mean_px", "_mean_py", "line_density")}
    for name in saved:
        setattr(_kicks, name, getattr(bunch, name))
    try:
        yield
    finally:
        for name, f in saved.items():
            setattr(_kicks, name, f)


def _set_energy(twiss, p0c):
    """Put the Twiss table of a kick at the reference momentum p0c."""
    twiss.particle_on_co.p0c = p0c
    beta0 = float(twiss.particle_on_co.beta0[0])
    twiss._data["gamma0"] = float(twiss.particle_on_co.gamma0[0])
    twiss._data["beta0"] = beta0
    twiss._data["T_rev0"] = twiss.circumference / (c * beta0)


class _BunchState:
    """Run a coefficient computation with the full bunch state."""

    communicator = None
    rng = None   # numpy Generator; its state goes in the checkpoint
    betatron_delta_kick = True   # False only in bench_ibs_dispersion.py

    def track(self, particles):
        """Kick with self.rng in place of xfields' unseeded generator."""
        random = particles._context.nplike_lib.random
        unseeded = random.default_rng
        random.default_rng = lambda: self.rng
        alive = particles.state > 0
        delta = particles.delta[alive].copy()
        try:
            with _whole_bunch(self.communicator):
                super().track(particles)
        finally:
            random.default_rng = unseeded
        if self.betatron_delta_kick:
            d_delta = particles.delta[alive] - delta
            for u, d in (("x", "dx"), ("px", "dpx"), ("y", "dy"),
                         ("py", "dpy")):
                getattr(particles, u)[alive] += (
                    self._twiss[d, self._name] * d_delta)

    def _on_bunch(self, particles, compute, **kwargs):
        alive = particles.state > 0
        if alive.any():
            _set_energy(self._twiss, float(particles.p0c[alive][0]))
        with _whole_bunch(self.communicator):
            return compute(particles, **kwargs)


class AnalyticalKick(_BunchState, xf.IBSAnalyticalKick):
    """IBSAnalyticalKick with the intensity and energy of the bunch."""

    def compute_kick_coefficients(self, particles, **kwargs):
        return self._on_bunch(
            particles, super().compute_kick_coefficients, **kwargs)


class KineticKick(_BunchState, xf.IBSKineticKick):
    """IBSKineticKick with the intensity and energy of the bunch."""

    def compute_kinetic_coefficients(self, particles):
        return self._on_bunch(
            particles, super().compute_kinetic_coefficients)


def make_kick(formalism, num_slices, rng):
    """IBS kick element of a formalism ('nagaitsev', 'kinetic', ...)
    drawing from the numpy Generator rng."""
    if formalism == "kinetic":
        kick = KineticKick(num_slices=num_slices)
    else:
        kick = AnalyticalKick(formalism=formalism, num_slices=num_slices)
    kick.rng = rng
    return kick
