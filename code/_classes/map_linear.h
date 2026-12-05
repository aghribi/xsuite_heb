#ifndef XSH_SEGMENTLINEAR_H
#define XSH_SEGMENTLINEAR_H

#include <headers/track.h>


GPUFUN
void SegmentLinear_track_local_particle(SegmentLinearData el,
                                        LocalParticle* part0){

    START_PER_PARTICLE_BLOCK(part0, part);
        double in[6];
        in[0] = LocalParticle_get_x(part);
        in[1] = LocalParticle_get_px(part);
        in[2] = LocalParticle_get_y(part);
        in[3] = LocalParticle_get_py(part);
        in[4] = LocalParticle_get_zeta(part);
        in[5] = LocalParticle_get_pzeta(part);
        double out[6];
        for (int i = 0; i < 6; ++i){
            out[i] = SegmentLinearData_get_co(el, i);
            for (int j = 0; j < 6; ++j){
                out[i] += SegmentLinearData_get_matrix(el, i, j)
                          * (in[j] - SegmentLinearData_get_co(el, j));
            }
        }
        LocalParticle_set_x(part, out[0]);
        LocalParticle_set_px(part, out[1]);
        LocalParticle_set_y(part, out[2]);
        LocalParticle_set_py(part, out[3]);
        LocalParticle_set_zeta(part, out[4]);
        LocalParticle_update_pzeta(part, out[5]);
    END_PER_PARTICLE_BLOCK;
}

#endif
