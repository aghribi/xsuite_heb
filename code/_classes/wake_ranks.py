"""Wake and transverse damper for a bunch split over MPI ranks.

In xfields 0.25.8 and xwakes 0.2.6 a communicator is read only by the
multi-bunch pipeline. With one bunch split over ranks, each rank slices
its own particles: the wake sees the charge N / ranks and the slice
means of its sub-bunch, and the damper acts on the centroid of its
sub-bunch (KNOWN_ISSUES 9).

The slicer sums weight, weight x coordinate and weight x second moment
per slice, so the sums of all ranks give the slices of the whole
bunch. They are summed after every slicing, before the wake convolution
reads them.
"""
import numpy as np
import xwakes as xw
from mpi4py import MPI


def sum_slices_over_ranks(slicer, communicator):
    """Make slicer.slice return the slices of the bunch on all ranks."""
    slice_rank = slicer.slice
    names = ["_num_particles"] + ["_sum_" + m for m in slicer.moments]

    def slice_bunch(particles, **kwargs):
        slice_rank(particles, **kwargs)
        for name in names:
            sums = getattr(slicer, name)
            total = np.array(sums)
            communicator.Allreduce(MPI.IN_PLACE, total, op=MPI.SUM)
            sums[:] = total

    slicer.slice = slice_bunch


class BunchDamper(xw.TransverseDamper):
    """TransverseDamper on the centroid of the bunch on all ranks.

    Same kick as xwakes 0.2.6 for one bunch: px, py of the particles in
    the slicer range move by -gain x their mean.
    """

    def __init__(self, communicator, **kwargs):
        super().__init__(**kwargs)
        self.communicator = communicator

    def track(self, particles, i_turn=0):
        i_slice = particles.particle_id * 0 - 999
        i_slot = particles.particle_id * 0 - 9999
        self.slicer.slice(particles, i_slice_particles=i_slice,
                          i_slot_particles=i_slot)
        (slot,) = self.slicer.bunch_selection
        in_bunch = i_slot == slot
        count = self.communicator.allreduce(int(in_bunch.sum()))
        for moment in ("px", "py"):
            u = getattr(particles, moment)
            mean = (self.communicator.allreduce(float(u[in_bunch].sum()))
                    / count)
            u[in_bunch] -= self.gains[moment] * mean
