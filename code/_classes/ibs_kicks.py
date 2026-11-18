"""IBS kicks for MPI tracking and energy ramps.

Two corrections to the xfields kicks, made each time the coefficients
are recomputed. xfields takes the beam intensity from the local
particles, that is N / (number of ranks) when the bunch is split over
MPI ranks. It also computes one Twiss table when the kick is configured
and reads gamma0, beta0 and T_rev0 from it at every turn, so on a ramp
they stay at the injection values. The optics does not depend on the
energy.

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
import xfields as xf
from scipy.constants import c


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
        local = float(particles.weight[alive].sum())
        if local > 0:
            _set_energy(self._twiss, float(particles.p0c[alive][0]))
        if self.communicator is None or local == 0:
            return compute(particles, **kwargs)
        total = self.communicator.allreduce(local)
        saved = particles.weight.copy()
        particles.weight[:] = saved * total / local
        try:
            return compute(particles, **kwargs)
        finally:
            particles.weight[:] = saved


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
