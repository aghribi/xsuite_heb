import os, sys, json
import scipy.constants as cst

sys.path.append('/afs/cern.ch/work/m/mmiglior/private/xsuite/2024')

settings_file_name = open('settings.json', 'r')
settings = json.load(settings_file_name)
settings_file_name.close()


###NEW###
local_file_name = 'data.npz'
momenta_x = 'momenta_x.npz'
momenta_y = 'momenta_y.npz'
momenta_z = 'momenta_z.npz'
eos_output_file_name1 = os.path.join(settings['output_directory_eos'],local_file_name)
eos_output_momenta_x = os.path.join(settings['output_directory_eos'],momenta_x)
eos_output_momenta_y = os.path.join(settings['output_directory_eos'],momenta_y)
eos_output_momenta_z = os.path.join(settings['output_directory_eos'],momenta_z)
if os.path.exists(eos_output_file_name1):
    print(eos_output_file_name1,'already exists')
    exit()
#########

import numpy as np
import xobjects as xo
import xtrack as xt
import xfields as xf
import xpart as xp
from xpart.longitudinal.rf_bucket import RFBucket

xp.enable_pyheadtail_interface()

from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField

context = xo.ContextCpu(omp_num_threads=0)

# FCC-ee Z
n_macroparticles   = settings['n_macroparticles']
Qx                 = settings['Qx']
Qy                 = settings['Qy']
chroma             = settings['chroma']
L                  = settings['L']
momentumCompaction = settings['momentumCompaction']
physemit_x         = settings['physemit_x']
physemit_y         = settings['physemit_y']
beta_x             = settings['beta_x']
beta_y             = settings['beta_y']
##Offsets in sigma
mean_x_init        = settings['mean_x_init']
mean_y_init        = settings['mean_y_init']
p0c                = settings['p0c']
nslice             = settings['nslice']
n_turns            = settings['n_turns']
bunch_intensity    = settings['N']

mass               = cst.m_e
charge             = cst.e # positron
energy             = 45.6e9
p0                 = energy * cst.e / cst.c
p_increment        = 0.
gamma              = (1 / (cst.c*mass) *np.sqrt(p0**2 + mass**2*cst.c**2))
beta               = np.sqrt(1 - gamma ** -2)
betagamma          = np.sqrt(gamma ** 2 - 1)

eq_emit_x          = gamma * physemit_x  # normalized emittance
eq_emit_y          = gamma * physemit_y
V_RF               = 79.e6
h_RF               = 121200
hV                 = V_RF * h_RF
f_RF               = h_RF*(beta*cst.c)/L
eq_sig_dp          = 3.9e-4

eta0               = momentumCompaction - gamma ** -2
Qs                 = np.sqrt(np.abs(cst.e) * np.abs(eta0) * hV / (2 * np.pi * p0 * np.sqrt(1 - gamma**-2) * cst.c))
R                  = L / (2 * np.pi)
beta_s             = np.abs(eta0 * R / Qs)
sigma_z            = eta0 * L * eq_sig_dp / (2 * np.pi * Qs)  # TODO
E_loss             = 0.0394e9    # energy lost per revolution turn [eV]
circumference      = L
abs_eta            = np.abs(momentumCompaction - 1/gamma**2)

damping_time_z_turns    = 1158
damping_time_x_turns    = 2*damping_time_z_turns
damping_time_y_turns    = 2*damping_time_z_turns

output_directory = settings['output_directory_afs']

#################################################################
# add Qs0 to json file and save it also in afs
#################################################################
phi_s = np.arcsin(E_loss/V_RF)
QS0 = Qs*np.sqrt(np.cos(phi_s))
settings['QS0'] = QS0
settings['gamma'] = gamma
settings_file_path = os.path.join(settings['output_directory_eos'], 'settings.json')
settings_file_name = os.path.basename(settings_file_path)
settings_file = open(settings_file_path, 'w')
json.dump(settings, settings_file)
settings_file.close()


#################################################################
# arcs (here they are all the same with half the phase advance) #
#################################################################

arc = xt.LineSegmentMap(
            length                     = L,
            qx                         = Qx,
            qy                         = Qy,
            betx                       = beta_x,
            bety                       = beta_y,
            bets                       = beta_s, #This trows an error with git version, you need to modify Xsuite localy in Xtrack/xtrack/beam_elements/elements.py in class LineSegmentMap l.1838 assert bets is None should be commented.
            longitudinal_mode          = 'nonlinear', #'linear_fixed_rf',
            momentum_compaction_factor = momentumCompaction,
            voltage_rf                 = [V_RF],
            frequency_rf               = [f_RF],
            lag_rf                     = [180 - np.rad2deg(np.arcsin(E_loss/V_RF))],
            damping_rate_x             = 2/damping_time_x_turns, # it is emittance damping time and not position as in PyHT, so factor 2 compared to that
            damping_rate_y             = 2/damping_time_y_turns, #
            damping_rate_s             = 2/damping_time_z_turns, #
            equ_emit_x                 = physemit_x,
            equ_emit_y                 = physemit_y,
            equ_emit_s                 = beta_s*eq_sig_dp**2,
            energy_increment           = -1 * E_loss,
)

#phi_s = np.arcsin(E_loss/arc.voltage_rf[0])
#z_s = circumference*phi_s/(2*np.pi*h_RF)

#rfbucket = RFBucket(
#    circumference   = circumference,
#    gamma           = gamma,
#    mass_kg         = cst.m_e,
#    charge_coulomb  = cst.e,
#    alpha_array     = [momentumCompaction],
#    harmonic_list   = [h_RF],
#    voltage_list    = [V_RF],
#    phi_offset_list = [180 - np.rad2deg(np.arcsin(E_loss/V_RF))],
#    p_increment     = 0
#)

#Q_s_corrected = rfbucket.Q_s*np.sqrt(np.cos(phi_s))

#eq_sigmaz = abs_eta * circumference * eq_sig_dp / (2*np.pi*Q_s_corrected)

######################
# Get some particles #
######################

particles = xp.Particles(_context  = context,
                         q0        = -1,
                         mass0     = xp.ELECTRON_MASS_EV,
                         p0c       = p0c,
                         x         = np.sqrt(physemit_x * beta_x) * (np.random.randn(n_macroparticles) + mean_x_init), #np.sqrt(eq_emit_x / betagamma) * (np.random.randn(n_macroparticles) + mean_x_init), #
                         px        = np.sqrt(physemit_x / beta_x) * np.random.randn(n_macroparticles), #np.sqrt(eq_emit_x / betagamma) * np.random.randn(n_macroparticles),#
                         y         = np.sqrt(physemit_y * beta_y) * (np.random.randn(n_macroparticles) + mean_y_init), # np.sqrt(eq_emit_y / betagamma) * (np.random.randn(n_macroparticles) + mean_y_init), #
                         py        = np.sqrt(physemit_y / beta_y) * np.random.randn(n_macroparticles), # np.sqrt(eq_emit_y / betagamma) * np.random.randn(n_macroparticles), #
                         zeta      = sigma_z * np.random.randn(n_macroparticles), #eq_sigmaz * np.random.randn(n_macroparticles), #
                         delta     = eq_sig_dp * np.random.randn(n_macroparticles),
                         weight    = bunch_intensity / n_macroparticles
                         )

particles.circumference = L # Needed by pyheadtail

#particles.zeta += circumference*(np.arcsin(E_loss/V_RF))/(2*np.pi*(arc.frequency_rf[0]*circumference/(beta*cst.c)))

initial_cut_tail_z = np.min(particles.zeta) - 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
initial_cut_head_z = np.max(particles.zeta) + 0.5*(np.max(particles.zeta)-np.min(particles.zeta))

##############
# Wake-field #
##############

wakefile = "/afs/cern.ch/work/m/mmiglior/private/xsuite/2024/wake_tot.txt"
slicer_for_wakefields = UniformBinSlicer(nslice, z_cuts=(initial_cut_tail_z, initial_cut_head_z))
waketable = WakeTable(
    wakefile, ["time", "longitudinal", "dipole_x", "dipole_y", "quadrupole_x", "quadrupole_y"]
)
wake_field = WakeField(slicer_for_wakefields, waketable)

#########
# Track #
#########

# Use the particle monitor to only track chunks of turns, this helps to not overload the memory. Saves data at every chunk so it is available in the exit folder during simulation.

elements = [arc, wake_field]
line = xt.Line(elements=elements)
line.build_tracker()

line.configure_radiation(model='quantum')

chunk_size = 10
n_chunk = int(np.ceil(settings['n_turns']/chunk_size))

#mean_x = np.zeros(settings['n_turns'],dtype=float)
mean_x = np.zeros(n_turns)
mean_y = np.zeros(n_turns)
mean_z = np.zeros(n_turns)
sigma_x = np.zeros(n_turns)
sigma_y = np.zeros(n_turns)
sigma_z = np.zeros(n_turns)
sigma_e = np.zeros(n_turns)
# mean_xp = np.zeros(settings['n_turns'],dtype=float)
# mean_yp = np.zeros(settings['n_turns'],dtype=float)
# mean_dp = np.zeros(settings['n_turns'],dtype=float)
# sigma_xp = np.zeros(settings['n_turns'],dtype=float)
# sigma_yp = np.zeros(settings['n_turns'],dtype=float)
# sigma_dp = np.zeros(settings['n_turns'],dtype=float)

max_mom_order = 10
mom_x = np.zeros((max_mom_order+1, n_turns))
mom_y = np.zeros((max_mom_order+1, n_turns))
mom_z = np.zeros((max_mom_order+1, n_turns))

# TO ADD
# x_of_z = np.zeros((n_slices, damp_slice_n_turns))
# y_of_z = np.zeros((n_slices, damp_slice_n_turns))
# Nx_of_z = np.zeros((n_slices, damp_slice_n_turns))
# Ny_of_z = np.zeros((n_slices, damp_slice_n_turns))


for i_chunk in range(n_chunk):
    print(f'Chunk {i_chunk}/{n_chunk}',particles.at_turn[0])
    monitor = xt.ParticlesMonitor(_context=context,
                              start_at_turn=i_chunk*chunk_size, stop_at_turn=(i_chunk+1)*chunk_size,
                              num_particles=settings['n_macroparticles'])
    line.track(particles,num_turns=chunk_size,turn_by_turn_monitor=monitor)
    mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average(monitor.x,axis=0)
    mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average(monitor.y,axis=0)
    mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average(monitor.zeta,axis=0)
    sigma_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.std(monitor.x,axis=0)
    sigma_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.std(monitor.y,axis=0)
    sigma_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.std(monitor.zeta,axis=0)
    sigma_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.std(monitor.delta,axis=0)

    # emits_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.std(monitor.x,axis=0)*np.std(monitor.px,axis=0)*gamma
    # emits_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.std(monitor.y,axis=0)*np.std(monitor.py,axis=0)*gamma

#******************************************************************************************
# evaluate momenta:
# '<x> [m], <x*(z-<z>)> [m**2], ...'
# '<y> [m], <y*(z-<z>)> [m**2], ...'
# '<z> [m], <(z-<z>)**2> [m**2], ...'
    
    mom_x[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
    mom_y[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
    mom_z[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
    z_centred = monitor.zeta-mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
    z_centred_powered = z_centred
    for ii in range(1, max_mom_order+1):
        mom_x[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((monitor.x*z_centred_powered),axis=0)
        mom_y[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((monitor.y*z_centred_powered),axis=0)
        z_centred_powered = z_centred_powered*z_centred
        mom_z[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((z_centred_powered),axis=0)


#******************************************************************************************

    if n_chunk%1000 == 0:
        with open(local_file_name,'wb') as myFile:
            np.savez_compressed(myFile,mean_x=mean_x,mean_y=mean_y,mean_z=mean_z,sigma_x=sigma_x, sigma_y = sigma_y, sigma_z = sigma_z, sigma_e = sigma_e)
        os.system(f'xrdcp -f {local_file_name} {eos_output_file_name1}')
        with open(momenta_x,'wb') as myFilex:
            np.savez_compressed(myFilex,mom_x=mom_x)
        os.system(f'xrdcp -f {momenta_x} {eos_output_momenta_x}')

        with open(momenta_y,'wb') as myFiley:
            np.savez_compressed(myFiley,mom_y=mom_y)
        os.system(f'xrdcp -f {momenta_y} {eos_output_momenta_y}')

        with open(momenta_z,'wb') as myFilez:
            np.savez_compressed(myFilez,mom_z=mom_z)
        os.system(f'xrdcp -f {momenta_z} {eos_output_momenta_z}')

        
with open(local_file_name,'wb') as myFile:
    np.savez_compressed(myFile,mean_x=mean_x,mean_y=mean_y,mean_z=mean_z,sigma_x=sigma_x, sigma_y = sigma_y, sigma_z = sigma_z, sigma_e = sigma_e)
os.system(f'xrdcp -f {local_file_name} {eos_output_file_name1}')

with open(momenta_x,'wb') as myFilex:
    np.savez_compressed(myFilex,mom_x=mom_x)
os.system(f'xrdcp -f {momenta_x} {eos_output_momenta_x}')

with open(momenta_y,'wb') as myFiley:
    np.savez_compressed(myFiley,mom_y=mom_y)
os.system(f'xrdcp -f {momenta_y} {eos_output_momenta_y}')

with open(momenta_z,'wb') as myFilez:
    np.savez_compressed(myFilez,mom_z=mom_z)
os.system(f'xrdcp -f {momenta_z} {eos_output_momenta_z}')

