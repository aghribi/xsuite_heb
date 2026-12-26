"""Equilibrium line density with the wake (Haissinski), for the start.

One-turn longitudinal model of the map: the xtrack LineSegmentMap RF
gain V sin(lag - k_rf zeta), the radiation loss U0 and the energy
change dE_w(zeta) from the wake of the bunch itself. The stationary
density with delta Gaussian is

    lambda(z) = K exp(-int F dz / (sigma_z0^2 V k_rf cos a)),
    F(z) = V sin(lag - k_rf z) - U0 + dE_w(z; lambda),

with sigma_z0 the bunch length the RF alone matches (KNOWN_ISSUES
44). dE_w comes from one pass of the xwakes element over one
macroparticle per grid point, so the wake convention is the tracking
one. Damped fixed-point iteration.
"""
import numpy as np
import xtrack as xt
import xwakes as xw
from scipy.constants import c as C_LIGHT

# Grid: +-20 sigma_z0 in 4000 points; halving the step changes mean
# and rms by < 1 um up to 2.5e11 (V23_PLAN.md, B44a)
HALF_WIDTH = 20.0
N_POINTS = 4000
DAMPING = 0.3
TOLERANCE = 1e-8
MAX_ITER = 1000


def wake_energy_change(z, lam, n_p, wake_df, particle_ref):
    """Energy change [eV] per particle at the grid points z from one
    pass of the longitudinal wake of the line density lam (1/m)."""
    dz = z[1] - z[0]
    wf = xw.WakeFromTable(wake_df, ["longitudinal"])
    wf.configure_for_tracking(zeta_range=(z[0] - dz / 2, z[-1] + dz / 2),
                              num_slices=z.size)
    p = xt.Particles(p0c=particle_ref.p0c[0], mass0=particle_ref.mass0,
                     q0=particle_ref.q0, zeta=z.copy(),
                     weight=np.maximum(n_p * lam * dz, 0.0))
    e0 = p.energy.copy()
    wf.track(p)
    return p.energy - e0


def solve(n_p, wake_df, particle_ref, voltage, u0, f_rf, lag_deg,
          sigma_z0):
    """Return the grid z [m] and the normalised line density [1/m].

    Raises RuntimeError when the iteration does not converge (above
    the microwave threshold a static solution may not exist).
    """
    k = 2 * np.pi * f_rf / C_LIGHT
    lag = np.deg2rad(lag_deg)
    z = np.linspace(-HALF_WIDTH * sigma_z0, HALF_WIDTH * sigma_z0, N_POINTS)
    dz = z[1] - z[0]
    temp = sigma_z0**2 * voltage * k * np.cos(np.pi - lag)
    f_rf_z = voltage * np.sin(lag - k * z) - u0
    lam = np.exp(-z**2 / (2 * sigma_z0**2))
    lam /= lam.sum() * dz
    for _ in range(MAX_ITER):
        force = f_rf_z
        if wake_df is not None and n_p:
            force = force + wake_energy_change(z, lam, n_p, wake_df,
                                               particle_ref)
        phi = np.concatenate(
            ([0.0], np.cumsum(0.5 * (force[1:] + force[:-1]) * dz)))
        new = np.exp(-(phi - phi.min()) / temp)
        new /= new.sum() * dz
        residual = np.abs(new - lam).max() / lam.max()
        lam = (1 - DAMPING) * lam + DAMPING * new
        if residual < TOLERANCE:
            return z, lam
    raise RuntimeError(f"Haissinski iteration not converged after "
                       f"{MAX_ITER} steps (residual {residual:.1e})")


def sample(z, lam, uniform):
    """Positions from the line density by the inverse CDF of uniform
    deviates in (0, 1)."""
    cdf = np.concatenate(([0.0], np.cumsum(0.5 * (lam[1:] + lam[:-1])
                                           * np.diff(z))))
    return np.interp(uniform, cdf / cdf[-1], z)
