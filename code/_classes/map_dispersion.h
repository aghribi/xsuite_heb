#ifndef XSH_DISPERSIONSHIFT_H
#define XSH_DISPERSIONSHIFT_H

#include <headers/track.h>


GPUFUN
void DispersionShift_track_local_particle(DispersionShiftData el,
                                          LocalParticle* part0){

    double const dx = DispersionShiftData_get_dx(el);
    double const dpx = DispersionShiftData_get_dpx(el);
    double const dy = DispersionShiftData_get_dy(el);
    double const dpy = DispersionShiftData_get_dpy(el);
    double const sign = DispersionShiftData_get_sign(el);

    START_PER_PARTICLE_BLOCK(part0, part);
        double const delta = LocalParticle_get_delta(part);
        // zeta term from the coordinates before the shift: the pair
        // (sign -1 then +1 at the same dispersion) is an exact inverse
        LocalParticle_add_to_zeta(part, -sign * (
            dpx * LocalParticle_get_x(part) - dx * LocalParticle_get_px(part)
            + dpy * LocalParticle_get_y(part) - dy * LocalParticle_get_py(part)
            ) / LocalParticle_get_rvv(part));
        LocalParticle_add_to_x(part, sign * dx * delta);
        LocalParticle_add_to_px(part, sign * dpx * delta);
        LocalParticle_add_to_y(part, sign * dy * delta);
        LocalParticle_add_to_py(part, sign * dpy * delta);
    END_PER_PARTICLE_BLOCK;
}

#endif
