#ifndef XSH_QUADRADIATIONLOSS_H
#define XSH_QUADRADIATIONLOSS_H

#include <headers/track.h>


GPUFUN
void QuadRadiationLoss_track_local_particle(QuadRadiationLossData el,
                                            LocalParticle* part0){

    double const betx = QuadRadiationLossData_get_betx(el);
    double const alfx = QuadRadiationLossData_get_alfx(el);
    double const bety = QuadRadiationLossData_get_bety(el);
    double const alfy = QuadRadiationLossData_get_alfy(el);
    double const dx = QuadRadiationLossData_get_dx(el);
    double const dpx = QuadRadiationLossData_get_dpx(el);
    double const dy = QuadRadiationLossData_get_dy(el);
    double const dpy = QuadRadiationLossData_get_dpy(el);
    double const x_co = QuadRadiationLossData_get_x_co(el);
    double const px_co = QuadRadiationLossData_get_px_co(el);
    double const y_co = QuadRadiationLossData_get_y_co(el);
    double const py_co = QuadRadiationLossData_get_py_co(el);
    double const delta_co = QuadRadiationLossData_get_delta_co(el);
    double const cx = QuadRadiationLossData_get_cx(el);
    double const cy = QuadRadiationLossData_get_cy(el);
    double const cd = QuadRadiationLossData_get_cd(el);

    START_PER_PARTICLE_BLOCK(part0, part);
        // Betatron part about the map closed orbit
        double const dd = LocalParticle_get_delta(part) - delta_co;
        double const x = LocalParticle_get_x(part) - x_co - dx * dd;
        double const px = LocalParticle_get_px(part) - px_co - dpx * dd;
        double const y = LocalParticle_get_y(part) - y_co - dy * dd;
        double const py = LocalParticle_get_py(part) - py_co - dpy * dd;
        double const jx = ((1 + alfx * alfx) / betx * x * x
                           + 2 * alfx * x * px + betx * px * px) / 2;
        double const jy = ((1 + alfy * alfy) / bety * y * y
                           + 2 * alfy * y * py + bety * py * py) / 2;
        // Photons along the motion: angles kept (pz_only = 0)
        LocalParticle_add_to_energy(part,
            -(cx * jx + cy * jy + cd * dd * dd), 0);
    END_PER_PARTICLE_BLOCK;
}

#endif
