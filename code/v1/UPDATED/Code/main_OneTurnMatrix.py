#!/usr/bin/env python
# coding: utf-8
# To convert: $jupyter nbconvert main_OneTurnMatrix_newMethod-SR-Wake.ipynb --to python
# or $jupyter nbconvert /eos/project-f/fcc-ee-ce/Ali/Code/main_OneTurnMatrix_newMethod-SR-Wake.ipynb --to python

from classes.Global_imports import *
from classes.Lattice import LATTICE
from classes.Beam import BEAM, BEAM_Parameters
from classes.Collective import WAKES, SynchrotronRadiation, IBS 
from classes.save_phase import SavePhaseMonitor
import time
from datetime import datetime

###############################
# Enable pyheadtail interface #
###############################
xp.enable_pyheadtail_interface()


#####################
# Simulation inputs #
#####################
mode = "inj90"
# frequency = 400001105.44058985
h_rf = 121649 * 2
# frequency = 400.786684e6
number_of_particles = int(1e5)
bunch_intensity = 2.3e10
num_turns = int(100e3)
device = "CPU"  # CPU or GPU should be in capital letter


beam_params = BEAM_Parameters(mode=mode, h_rf=h_rf)
E0 = physical_constants["electron mass energy equivalent in MeV"][0]*1e6
gamma = 1 + beam_params.Etot / E0

##################
# Switch context #
##################

if device == "CPU":
    print("No GPU!, start using CPU instead.")
    context = xo.ContextCpu(omp_num_threads=0)
else:
    context = xo.ContextCupy(device=0)
    print(context)
    print("GPU has been found")

##################
# creating line  #
##################
path_JSon = "../Input_data/PA31_2023_02_09_10_23.json"
path_SEQ = "../Input_data/FCCee_heb_modeZ_thin.seq"
seq_name = "fcc_heb"
RF_info = {"voltage": beam_params.V_RF, "frequency": beam_params.freq, "lag": 180}# beam_params.lag}
for k,v in RF_info.items():
    print(f"{k} is {v:0.2f}")
# lat = LATTICE(seq_name=seq_name, path=path_SEQ, gamma=gamma)
lat = LATTICE(seq_name=seq_name, context=context,
              RF_info=RF_info, path=path_JSon,
              gamma=gamma, qx=beam_params.Q_x, qy=beam_params.Q_y)
# lat.test_line = True
lat.is_json = True
# lat.is_seq = True
line = lat.line
lat.RF_ON = True
tw = line.twiss()#method="4d")#eneloss_and_damping=True)
# # line.use_simple_bends = True

# R = tw["circumference"] / (2 * np.pi)
# #####################################
# beta_s = tw["qs"] * (R * beam_params.eta) #TODO: correct it
#####################################
# smooth_beta_x = R / beam_params.Q_x
# smooth_beta_y = R / beam_params.Q_y

# from Gianni file, no calculation has been done. # TODO: check these
q_x_set = 0.18
q_y_set = 0.22
Q_s_set = 0.025

beta_x = 1.0
beta_y = 10.0
alpha_x = 0.0
alpha_y = 0.0
energy = 45.6

gamma_x = (1.0 + alpha_x**2) / beta_x
gamma_y = (1.0 + alpha_y**2) / beta_y

damping_rate_x = 5e-4
damping_rate_y = 1e-3
damping_rate_s = 2e-3

equ_emit_x = 0.3e-9
equ_emit_y = 1e-12
equ_length = 3.5e-3
equ_delta = 3.8e-4
beta_s = equ_length / equ_delta
equ_emit_s = equ_length * equ_delta

arc = xt.LinearTransferMatrix(
    _context=context,
    Q_x=q_x_set,
    Q_y=q_y_set,
    Q_s=Q_s_set,
    beta_s=beta_s,
    beta_x_0=beta_x,
    beta_y_0=beta_y,
    beta_x_1=beta_x,
    beta_y_1=beta_y,
    alpha_x_0=alpha_x,
    alpha_y_0=alpha_y,
    alpha_x_1=alpha_x,
    alpha_y_1=alpha_y,
    damping_rate_x=damping_rate_x,
    damping_rate_y=damping_rate_y,
    damping_rate_s=damping_rate_s,
    equ_emit_x=equ_emit_x,
    equ_emit_y=equ_emit_y,
    equ_emit_s=equ_emit_s,
)


# arc = xt.LineSegmentMap(
#     _context=context,
#     alfx= 0, #np.mean(tw["alfx"]),
# #     betx=np.mean(tw["betx"]),# np.mean(tw["betx1"])],
#     betx = smooth_beta_x,
#     alfy= 0, #np.mean(tw["alfy"]),
# #     bety=np.mean(tw["bety"]),# np.mean(tw["bety1"])],
#     bety=smooth_beta_y,
#     dx = 0, #np.mean(tw["dx"]),
#     dy = 0, #np.mean(tw["dy"]),
#     dpx = 0, #np.mean(tw["dpx"]),
#     dpy = 0, #np.mean(tw["dpy"]),
# #     qx=tw["qx"],
#     qx = beam_params.Q_x,
# #     qy=tw["qy"],
#     qy = beam_params.Q_y,
#     qs = tw["qs"],         #TODO: correct it
# #     qs = beam_params.Qs,
#     bets=beta_s,           #TODO: correct it
#     voltage_rf = beam_params.V_RF,
#     frequency_rf = beam_params.freq,
#     lag_rf = beam_params.lag,
    
#     damping_rate_x=damping_rate_x,
#     damping_rate_y=damping_rate_y,
#     damping_rate_s=damping_rate_s,
#     equ_emit_x=equ_emit_x,
#     equ_emit_y=equ_emit_y,
#     equ_emit_s=equ_emit_s,
#     detx_x=0.0,
#     detx_y=0.0,
#     dety_y=0.0,
#     dety_x=0.0,
#     energy_ref_increment=0.0,
#     energy_increment=0,
# )

# ############################ #
#          Wakefield           #
# ############################ #
path="../Input_data/Wake"
wake = WAKES(line, tw, limit_z=7*beam_params.sigma_z, path_to_wake=path)
wake.use_wake = True
if wake.use_wake:
#     # line.build_tracker(_context=context)
    line.tracker = xt.Tracker(line=line, _context=context)


# Synchrotron Radiation
# SR_params = dict(
#     damping_time_z_turns=beam_params.damping_time_z_turns,
#     damping_time_x_turns=beam_params.damping_time_x_turns,
#     damping_time_y_turns=beam_params.damping_time_y_turns,
#     eq_sig_dp=beam_params.sig_e_eq,
#     E_loss=beam_params.E_loss,
#     epsn_x=beam_params.epsnx_eq,
#     epsn_y=beam_params.epsny_eq,
#     # epsn_x=beam_params.emin_x,
#     # epsn_y=beam_params.emin_y,
#     twiss=tw,
#     model="mean")  # model can be "mean" or "quantum", check the wiki for the difference

# SR = SynchrotronRadiation(line, **SR_params)
# SR.add_SR_PyHT = True
# SR.add_SR_XS = False

# if SR.add_SR_PyHT:# or SR.add_SR_XS:
#     #TODO: CHECK GPU pyheadtail
#     # line.build_tracker(_context=context)
#     if isinstance(line, tuple):
#         line.unfreeze()
#     line.tracker = xt.Tracker(line=line, _context=context)

# line_wo_collective = line = xt.Line(elements=[arc])
# line_wo_collective.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=gamma)
# line_wo_collective.build_tracker()
# twiss_wo = line_wo_collective.twiss()
# IBS instance
# IB = IBS(line, twiss=twiss_wo, IBS_steps=50, mode='simple')   # WORK iN progress
# IB.add_IBS = True # #TODO: complete the module
# if IB.add_IBS:
#     line.tracker = xt.Tracker(line=line, _context=context)

# print("creating line #########################################")
# line = xt.Line(elements=[
#     arc,
#     wake.wakefield,
#     # SR.SynchrotronRadiationLong,
#     # SR.SynchrotronRadiationTrans,
#     # IB.Negative_IBS
# ])
# line.build_tracker(_context=context)
# line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=gamma)
# # line.configure_radiation(model="mean")

####################
# creating beam    #
####################
print("creating beam #########################################")
# part = xp.Particles(
#     _context=context,
#     x=[10 * np.sqrt(equ_emit_x * beta_x)],
#     y=[10 * np.sqrt(equ_emit_y * beta_y)],
#     zeta=[10 * np.sqrt(equ_emit_s * beta_s)],
#     p0c=energy * 1e9,
# )
# part._init_random_number_generator()
beam_input = dict(
    tracker=line.tracker,
    num_particles=number_of_particles,
    bunch_intensity=bunch_intensity,
    nemitt_x=beam_params.emin_x,  # do we need emitnx_eq ?? #TODO
    nemitt_y=beam_params.emin_y,
    nemitt_z=beam_params.emit_z,  # definition in BeamParam class (if necessary, change the definition) #TODO
    sigma_z=beam_params.sigma_z,
    sigma_e=beam_params.sigma_e,
    line=line,
#     line=line,
    distribution="matched_gaussian",
    gamma=gamma,
    tw=tw,
)
# ------------------------------------------ #
#                   BEAM                     #
# ------------------------------------------ #
beam = BEAM(context=context, p0c=beam_params.Etot * e, x=0, y=0, px=0, py=0, **beam_input)
beam.based_on_ref_particle = True
# beam.xsuite_beam = True
# beam.PyHT_beam = True


part = beam.particle


print("creating line #########################################")
line = xt.Line(elements=[
    arc,
    wake.wakefield,
    # SR.SynchrotronRadiationLong,
    # SR.SynchrotronRadiationTrans,
    # IB.Negative_IBS
])
line.build_tracker(_context=context)
line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=gamma)
# line.configure_radiation(model="mean")

# ------------------------------------------ #
#                  plot BEAM                 #
# ------------------------------------------ #
def plt_his(X:np.array, title:str)-> None:
    counts, bins = np.histogram(X, bins=500)
    plt.stairs(counts, bins)
    plt.hist(bins[:-1], bins, weights=counts)
    plt.title(title)
    plt.savefig('hist.png')

if isinstance(part._context, xo.ContextCpu):
    plt_his(part.y, title="y")
    plt_his(part.x, title="x")
else:
    plt_his(part.copy(_context=xo.ContextCpu()).x, title=" x NOt CPU")
    plt_his(part.copy(_context=xo.ContextCpu()).y, title=" y NOt CPU")


# phaseM = xp.PhaseMonitor(line=line, num_particles=number_of_particles, twiss=line.twiss())
x = np.zeros(num_turns)
y = np.zeros(num_turns)
z = np.zeros((num_turns, 2), dtype=np.float128)

px = np.zeros(num_turns)
py = np.zeros(num_turns)
pz = np.zeros((num_turns, 2), dtype=np.float128)

epsn_x = np.zeros(num_turns)
epsn_y = np.zeros(num_turns)
epsn_z = np.zeros(num_turns)

sigma_z = np.zeros(num_turns)
delta_e = np.zeros(num_turns)
sigma_x = np.zeros(num_turns)
sigma_y = np.zeros(num_turns)
def RMS(bunch):
    sigma_z = np.sqrt(np.mean(np.square(bunch.zeta[0])))
    delta_e = np.sqrt(np.mean(np.square(bunch.delta[0])))
    sigma_x = np.sqrt(np.mean(np.square(bunch.x[0])))
    sigma_y = np.sqrt(np.mean(np.square(bunch.y[0])))
    return sigma_z, delta_e, sigma_x, sigma_y

def plot_turn(turn_number, sigma_z, delta_e, sigma_x, sigma_y):
    plt.close('all')
    fig, ax = plt.subplots(2,2, figsize=(15, 15))
    fig.suptitle(f"Turn number: {turn_number+1}")

    ax[0,0].plot(sigma_z[:turn_number])
    ax[0,0].set_title("$\sigma_z$")
    ax[0,0].set_ylabel("$\sigma_z$")
    ax[0,0].set_xlabel("turns")

    ax[0,1].plot(delta_e[:turn_number])
    ax[0,1].set_title("$\delta_z$")
    ax[0,1].set_ylabel("$\delta_z$")
    ax[0,1].set_xlabel("turns")


    ax[1,0].plot(sigma_x[:turn_number])
    ax[1,0].set_title("$\sigma_x$")
    ax[1,0].set_ylabel("$\sigma_x$")
    ax[1,0].set_xlabel("turns")
    
    ax[1,1].plot(sigma_y[:turn_number])
    ax[1,1].set_title("$\sigma_y$")
    ax[1,1].set_ylabel("$\sigma_y$")
    ax[1,1].set_xlabel("turns")
    fig_path = f"../Results/img_turn_{bunch_intensity:.1e}"
    if not os.path.exists(fig_path):
        os.mkdir(fig_path)
    plt.savefig(os.path.join(fig_path, f"img_{turn_number+1:0>{6}}.png"))
    

# ------------------------------------------ #
#                   TRACKING                 #
# ------------------------------------------ #
# line.tracker.optimize_for_tracking()   # This one doesn't work with collective effects
print("track #########################################")

start = time.time()
for turn in range(num_turns):
    # print on Console
    if turn == 0 or not (turn+1) % 1000:
        now = datetime.now()
        current_time = now.strftime("%H:%M:%S")
        print(f"run ----- > {turn+1:{6}}/{num_turns}. -----> time: {current_time}")
        plot_turn(turn, sigma_z, delta_e, sigma_x, sigma_y)
    #phaseM.measure(particles=part) # This command requires lots of Hard disk space. Not recommended here. 
    
    if not device=='CPU':
        part0 = part.copy(_context=xo.ContextCpu())
    else:
        # print("Divice is CPU")
        part0 = part
    x[turn] = part0.x[0]
    y[turn] = part0.y[0]
    z[turn] = [turn, part0.zeta[0]]

    px[turn] = part0.px[0]
    py[turn] = part0.py[0]
    pz[turn] = [turn, part0.delta[0]]
    sigma_z[turn], delta_e[turn], sigma_x[turn],sigma_y[turn] = RMS(part0)
    # x[turn] = np.average(part0.x)
    # y[turn] = np.average(part0.y)
    # z[turn] = [turn, np.average(part0.zeta)]

    # px[turn] = np.average(part0.px)
    # py[turn] = np.average(part0.py)
    # pz[turn] = [turn, np.average(part0.delta)]
    # sigma_z[turn], delta_e[turn], sigma_x[turn],sigma_y[turn] = RMS(part0)

    # track
    # arc.track(part)
    line.track(part)#, turn_by_turn_monitor=True)



print(f"Run for {number_of_particles:0.2e} particles and {num_turns:0.0f} turns has been finished in: {(time.time()-start)/60:0.1f} min ")

# qx = phaseM.qx
# qy = phaseM.qy

# plt.scatter(qx, qy)
# plt.xlabel('Qx')
# plt.ylabel('Qy')
# plt.show()


plt.plot(x)  #data for every 500 turns
plt.savefig('x.png')


plt.plot(y) #data for every 500 turns
plt.savefig('y.png')


plt.scatter(z[:, 0], sigma_z)
plt.savefig('sigma_z.png')


plt.plot(delta_e)
plt.savefig('delta_e.png')



