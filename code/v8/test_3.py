
# 1.78 it/s const for 1000 particles
# 2.34 s/it for 10000 particles
# on gpu v100 80Gb



n_turns = 10000
chunk_size = 1
bunch_intensity = 4.5e10
n_macroparticles = 1000
n_chunk = int(np.ceil(n_turns/chunk_size))
ctxomp = xo.ContextCupy()

M = beam_param2(mode='z')
fodo_json = 'heb_ring_withcav.json'

inputs_ = {
    'bunch_intensity' : bunch_intensity,
    'n_macroparticles' : n_macroparticles,
    'optics_file' : fodo_json,
}

# creating line
line = xt.Line.from_json(fodo_json)
particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
line.particle_ref = particle_ref
#slicing the line
line.slice_thick_elements(
slicing_strategies=[
    # Slicing with thin elements
    xt.Strategy(slicing=xt.Teapot(2)), # (1) Default applied to all elements
    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend), # (2) Selection by element type
    xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),  # (4) Selection by element type
    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),  # (4) Selection by element type
])

line.build_tracker()

line.configure_radiation(model='mean')

line_omp = line.copy(_context=ctxomp)

tw = line.twiss(method="6d", eneloss_and_damping=True)
df = tw.to_pandas()
index = df.dx.idxmin()

ibs_kick = xf.IBSKineticKick(num_slices=50)
line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=index, update_every=1)
ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)

monitor = xt.ParticlesMonitor(_context=ctxomp,
                        start_at_turn=0, stop_at_turn=n_turns,
                        num_particles=n_macroparticles)

emit_mon = xc.EmittanceMonitor.install(line=line_omp, name="EmittanceMonitor", at=0, stop_at_turn=n_turns)
line_omp.append('monitor', monitor)
env = line.env
line_omp.append('ibskick', env.elements['ibskick'])
line_omp.build_tracker(_context=ctxomp)

particles = xp.generate_matched_gaussian_bunch(
    num_particles=n_macroparticles,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_z=M.sigmaz,
    total_intensity_particles=bunch_intensity,
    line=line,
    _context=ctxomp,
)
# particles_omp = particles.copy(_context=ctxomp)

print('tracking')
pbar = tqdm(range(n_chunk))
for i_chunk in pbar:
    line_omp.track(particles, num_turns=chunk_size, turn_by_turn_monitor=True, with_progress=False)
    dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_)