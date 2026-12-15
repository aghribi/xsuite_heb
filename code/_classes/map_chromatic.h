#ifndef XSH_CHROMATICFRAME_H
#define XSH_CHROMATICFRAME_H

#include <headers/track.h>


// Row k of coef and its derivative at delta (Horner)
GPUFUN
void ChromaticFrame_poly(ChromaticFrameData el, int k, double delta,
                         double* v, double* dv){
    *v = 0;
    *dv = 0;
    for (int i = 4; i >= 0; --i){
        *dv = *dv * delta + *v;
        *v = *v * delta + ChromaticFrameData_get_coef(el, k, i);
    }
}


GPUFUN
void ChromaticFrame_track_local_particle(ChromaticFrameData el,
                                         LocalParticle* part0){

    double const sign = ChromaticFrameData_get_sign(el);
    double const dx = ChromaticFrameData_get_disp(el, 0);
    double const dpx = ChromaticFrameData_get_disp(el, 1);
    double const dy = ChromaticFrameData_get_disp(el, 2);
    double const dpy = ChromaticFrameData_get_disp(el, 3);

    START_PER_PARTICLE_BLOCK(part0, part);
        double const delta = LocalParticle_get_delta(part);
        double const rvv = LocalParticle_get_rvv(part);
        double u[4];
        u[0] = LocalParticle_get_x(part);
        u[1] = LocalParticle_get_px(part);
        u[2] = LocalParticle_get_y(part);
        u[3] = LocalParticle_get_py(part);
        // To betatron coordinates, as DispersionShift with sign -1
        double zeta = LocalParticle_get_zeta(part)
            + (dpx * u[0] - dx * u[1] + dpy * u[2] - dy * u[3]) / rvv;
        u[0] -= dx * delta;
        u[1] -= dpx * delta;
        u[2] -= dy * delta;
        u[3] -= dpy * delta;

        // Per plane (q, p) -> M (q, p), M = A(delta) A0^-1 =
        // [[a, 0], [c, 1 / a]]. g is the zeta generator on the
        // coordinates before the forward change: zeta -= g / rvv
        // forward, += back (Poisson brackets of q', p' with zeta').
        double g = 0;
        for (int p = 0; p < 2; ++p){
            double b, db, al, dal;
            ChromaticFrame_poly(el, 2 * p, delta, &b, &db);
            ChromaticFrame_poly(el, 2 * p + 1, delta, &al, &dal);
            double const b0 = ChromaticFrameData_get_beta0(el, p);
            double const al0 = ChromaticFrameData_get_alpha0(el, p);
            double const s = sqrt(b * b0);
            double const a = sqrt(b / b0);
            double const c = (al0 - al) / s;
            double const da = a * db / (2 * b);
            double const dc = -dal / s - (al0 - al) * db / (2 * b * s);
            double const dd = -db / (2 * b * a);
            double q = u[2 * p];
            double pq = u[2 * p + 1];
            if (sign < 0){
                // Inverse [[1 / a, 0], [-c, a]]
                double const q0 = q / a;
                pq = -c * q + a * pq;
                q = q0;
                u[2 * p] = q;
                u[2 * p + 1] = pq;
            }
            else{
                u[2 * p] = a * q;
                u[2 * p + 1] = c * q + pq / a;
            }
            g += 0.5 * (a * dc - c * da) * q * q + a * dd * q * pq;
        }
        zeta -= sign * g / rvv;

        // Back to physical coordinates, as DispersionShift with sign +1
        zeta -= (dpx * u[0] - dx * u[1] + dpy * u[2] - dy * u[3]) / rvv;
        u[0] += dx * delta;
        u[1] += dpx * delta;
        u[2] += dy * delta;
        u[3] += dpy * delta;

        LocalParticle_set_x(part, u[0]);
        LocalParticle_set_px(part, u[1]);
        LocalParticle_set_y(part, u[2]);
        LocalParticle_set_py(part, u[3]);
        LocalParticle_set_zeta(part, zeta);
    END_PER_PARTICLE_BLOCK;
}

#endif
