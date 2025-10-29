from classes.Global_imports import *
from classes.Lattice import LATTICE
from classes.Beam import BEAM, BEAM_Parameters
from classes.Collective import WAKES, SynchrotronRadiation, IBS
from classes.save_phase import SavePhaseMonitor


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
number_of_particles = int(1e4)
bunch_intensity = 1e10
num_turns = int(0.1e5)

try:
    if sys.argv[1]:
        print(f"Device is set to {sys.argv[1]}, base on input")
        device = str(sys.argv[1])
        Log_files = glob(f"LOG_{device.lower()}*")
        for file in Log_files:
            if not sys.argv[2] in file:
                os.remove(file)
        print(f"LOG files for {device} are deleted. New LOG file will be created")
except:
    print("Default device is CPU")
    device = "CPU"  # CPU or GPU should be in capital letter


beam_params = BEAM_Parameters(mode=mode, h_rf=h_rf)
E0 = physical_constants["electron mass energy equivalent in MeV"][0]*1e6
gamma = 1 + beam_params.Etot / E0

##################
# Switch context #
##################


if device == "CPU":
    print("No GPU!, start using CPU instead.")
    context = xo.ContextCpu()
else:
    print("GPU has been found")
    context = xo.ContextCupy(device=0)

##################
# creating line  #
##################
path_JSon = "../Input_data/PA31_2023_02_09_10_23.json"
path_SEQ = "../Input_data/FCCee_heb_modeZ_thin.seq"
seq_name = "fcc_heb"
# RF_info = {"voltage": 1291666.6666666667, "frequency": 400001105.44058985, "lag": 180.0}
RF_info = {"voltage": beam_params.V_RF, "frequency": beam_params.freq, "lag": beam_params.lag}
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
tw = line.tracker.twiss()

# Wakefield
wake = WAKES(line, tw, limit_z=7*beam_params.sigma_z)
wake.use_wake = False
if wake.use_wake:
    line.tracker = xt.Tracker(line=line, _context=context)

# Synchrotron Radiation
SR_params = dict(
    damping_time_z_turns=beam_params.damping_time_z_turns,
    damping_time_x_turns=beam_params.damping_time_x_turns,
    damping_time_y_turns=beam_params.damping_time_y_turns,
    eq_sig_dp=beam_params.sig_e_eq,
    E_loss=beam_params.E_loss,
    epsn_x=beam_params.epsnx_eq,
    epsn_y=beam_params.epsny_eq,
    # epsn_x=beam_params.emin_x,
    # epsn_y=beam_params.emin_y,
    twiss=tw,
    model="mean")  # model can be "mean" or "quantum", check the wiki for the difference

SR = SynchrotronRadiation(line, **SR_params)
SR.add_SR_PyHT = True
SR.add_SR_XS = False

if SR.add_SR_PyHT:# or SR.add_SR_XS:
    #TODO: CHECK GPU pyheadtail
    # line.build_tracker(_context=context)
    line.tracker = xt.Tracker(line=line, _context=context)

####################
# creating beam    #
####################

beam_input = dict(
    tracker=line.tracker,
    num_particles=number_of_particles,
    bunch_intensity=bunch_intensity,
    nemitt_x=beam_params.emin_x,  # do we need emitnx_eq ?? #TODO
    nemitt_y=beam_params.emin_y,
    nemitt_z=beam_params.emit_z,  # definition in BeamParam class (if necessary, change the definition) #TODO
    sigma_z=beam_params.sigma_z,
    line=line,
    distribution="matched_gaussian",
    gamma=gamma,
    tw=tw,
)


IB = IBS(line, twiss=tw, IBS_steps=5, mode='simple')   # WORK iN progress
IB.add_IBS = False # #TODO: complete the module
if IB.add_IBS:
    line.tracker = xt.Tracker(line=line, _context=context)

# if any([wake.use_wake, SR.add_SR_PyHT, SR.add_SR_XS, IB.add_IBS]):
#     print("Building the tracker one more time")
#     line.tracker = xt.Tracker(line=line, _context=context)
# ------------------------------------------ #
#                   BEAM                     #
# ------------------------------------------ #
beam = BEAM(context=context, p0c=beam_params.Etot * e, x=0, y=0, **beam_input)
beam.based_on_ref_particle = True

part = beam.particle
# ------------------------------------------ #
#                   TRACKING                 #
# ------------------------------------------ #

phaseM = xp.PhaseMonitor(line.tracker, num_particles=number_of_particles, twiss=line.tracker.twiss())
x = np.zeros(num_turns)
y = np.zeros(num_turns)
z = np.empty((num_turns, 2), dtype=np.float128)

px = np.zeros(num_turns)
py = np.zeros(num_turns)
pz = np.empty((num_turns, 2), dtype=np.float128)

# line.tracker.optimize_for_tracking()   # This one doesn't work with collective effects
for turn in range(num_turns):
    if not turn % 10:
        print(f"run ----- > {turn+1}/{num_turns}.")

    # Monitoring
    part0 = part.copy(_context=xo.ContextCpu())
    phaseM.measure(particles=part)
    x[turn] = np.average(part0.x[part0.state>0])
    y[turn] = np.average(part0.y[part0.state>0])
    z[turn] = [turn, np.average(part0.z[part0.state>0])]
    px[turn] = np.average(part0.px[part0.state > 0])
    py[turn] = np.average(part0.py[part0.state > 0])
    pz[turn] = [turn, np.average(part0.dp[part0.state>0])]
    # track
    line.tracker.track(part)


# for k, v in phaseM.twiss.items():
#     print(k, type(v))
# with h5py.File("twiss.h5", 'w') as file:
#     for k,v in phaseM.twiss.items():
#         file.create_dataset(name=k, data=list(v))
# if not os.path.exists("temp"):
#     os.mkdir("temp")
# for k, v in phaseM.twiss.items():
#     with open(f"./temp/{k}.txt", 'w') as file:
#         print(k)
#         file.write(str(v))

# with open("phaseM_results.pkl", 'wb+') as file:
#     pickle.dump(phaseM.twiss, file=file)
saveing = SavePhaseMonitor(phaseM, mode=device)
saveing.twiss()
saveing.tune()
saveing.h5.close()
XYZ = np.hstack((np.hstack((z, x.reshape(-1,1))), y.reshape(-1,1)))
with h5py.File(f"../Results/XYZ_results_{device}.h5", 'w') as file:
    file.create_dataset("XYZ", data=XYZ)
PXYZ = np.hstack((np.hstack((pz, px.reshape(-1,1))), py.reshape(-1,1)))
with h5py.File(f"../Results/PXYZ_results_{device}.h5", 'w') as file:
    file.create_dataset("PXYZ", data=XYZ)


print("Done")
if device == "CPU":
    from plots import *
    phasor(device)
    # pxyz(device)
    xyz(device)