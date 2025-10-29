import os, sys, json
import scipy.constants as cst

sys.path.append('/afs/cern.ch/work/m/mmiglior/private/xsuite/2025')

settings_file_name = open('settings.json', 'r')
settings = json.load(settings_file_name)
settings_file_name.close()


###NEW###
local_file_name = 'data.npz'
momenta_x = 'momenta_x.npz'
momenta_y = 'momenta_y.npz'
momenta_z = 'momenta_z.npz'
slice_z_centre = 'slice_z.npz'
slice_analysis_x = 'slice_x.npz'
slice_analysis_y = 'slice_y.npz'
eos_output_file_name1 = os.path.join(settings['output_directory_eos'],local_file_name)
eos_output_momenta_x = os.path.join(settings['output_directory_eos'],momenta_x)
eos_output_momenta_y = os.path.join(settings['output_directory_eos'],momenta_y)
eos_output_momenta_z = os.path.join(settings['output_directory_eos'],momenta_z)
eos_output_slices_z = os.path.join(settings['output_directory_eos'],slice_z_centre)
eos_output_slices_x = os.path.join(settings['output_directory_eos'],slice_analysis_x)
eos_output_slices_y = os.path.join(settings['output_directory_eos'],slice_analysis_y)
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
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper

context = xo.ContextCpu(omp_num_threads=0)

# FCC-ee Z
n_macroparticles   = settings['n_macroparticles']
Qx                 = settings['Qx']
Qy                 = settings['Qy']
chroma             = settings['chroma']
circumference      = settings['circumference']
momentumCompaction = settings['momentumCompaction']
physemit_x         = settings['physemit_x']
physemit_y         = settings['physemit_y']
beta_x             = settings['beta_x']
beta_y             = settings['beta_y']
sigma_e0           = settings['sigma_e0']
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
f_RF               = h_RF*(beta*cst.c)/circumference


eta0               = momentumCompaction - gamma ** -2
Qs                 = np.sqrt(np.abs(cst.e) * np.abs(eta0) * hV / (2 * np.pi * p0 * np.sqrt(1 - gamma**-2) * cst.c))
E_loss             = 0.0391e9    # energy lost per revolution turn [eV]
abs_eta            = np.abs(momentumCompaction - 1/gamma**2)

damping_time_z_turns    = 1158
damping_time_x_turns    = 2*damping_time_z_turns
damping_time_y_turns    = 2*damping_time_z_turns

 # Damper
damping_time_x = 4  # [turns]
damping_time_y = 4  # [turns]
phase_dx = 90 # degrees, 90 pure resistive
phase_dy = 90 # degrees, 90 pure resistive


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

sigma_z            = np.abs(eta0) * circumference * sigma_e0 / (2 * np.pi * QS0)
#beta_s             = sigma_z/sigma_e0

#################################################################
# arcs (here they are all the same with half the phase advance) #
#################################################################

arc = xt.LineSegmentMap(
            length                     = circumference,
            qx                         = Qx,
            qy                         = Qy,
            dqx                        = chroma[0],
            dqy                        = chroma[1],
            betx                       = beta_x,
            bety                       = beta_y,

            longitudinal_mode          = 'nonlinear', #'linear_fixed_rf',
            momentum_compaction_factor = momentumCompaction,
            voltage_rf                 = [V_RF],
            frequency_rf               = [f_RF],
            lag_rf                     = [180 - np.rad2deg(np.arcsin(E_loss/V_RF))],
            damping_rate_x             = 2/damping_time_x_turns, # it is emittance damping time and not position as in PyHT, so factor 2 compared to that
            damping_rate_y             = 2/damping_time_y_turns, #
            damping_rate_zeta          = 2/damping_time_z_turns, #
#            equ_emit_x                 = physemit_x,
#            equ_emit_y                 = physemit_y,
#            equ_emit_s                 = sigma_z*sigma_e0,
            gauss_noise_ampl_px        = np.sqrt(physemit_x/beta_x)*np.sqrt(4/damping_time_x_turns),
            gauss_noise_ampl_py        = np.sqrt(physemit_y/beta_y)*np.sqrt(4/damping_time_y_turns),
            gauss_noise_ampl_pzeta     = sigma_e0/beta**2*np.sqrt(4/damping_time_z_turns),
            energy_increment           = -1 * E_loss,
)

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
                         delta     = sigma_e0 * np.random.randn(n_macroparticles),
                         weight    = bunch_intensity / n_macroparticles
                         )

particles.circumference = circumference # Needed by pyheadtail

#particles.zeta += circumference/(2*np.pi*h_RF)*phi_s

initial_cut_tail_z = np.min(particles.zeta) - 0.6*(np.max(particles.zeta)-np.min(particles.zeta))
initial_cut_head_z = np.max(particles.zeta) + 0.6*(np.max(particles.zeta)-np.min(particles.zeta))

##############
# Wake-field #
##############

wakefile = "/afs/cern.ch/work/m/mmiglior/private/xsuite/2025/wake_tot.txt"
slicer_for_wakefields = UniformBinSlicer(nslice, z_cuts=(initial_cut_tail_z, initial_cut_head_z))
waketable = WakeTable(
    wakefile, ["time", "longitudinal", "dipole_x", "dipole_y", "quadrupole_x", "quadrupole_y"]
)

#waketable.wake_table.pop("longitudinal")
# waketable.wake_table['longitudinal'] *= 2 
# waketable.wake_table['dipole_x'] *= 2 
# waketable.wake_table['dipole_y'] *= 2 
# waketable.wake_table['quadrupole_x'] *= 2 
# waketable.wake_table['quadrupole_y'] *= 2 
wake_field = WakeField(slicer_for_wakefields, waketable)
plot_wake = wake_field #added this line for consistent notation with PyHT

##############
# damper #
##############
damper_x = TransverseDamper(dampingrate_x=damping_time_x, dampingrate_y=0,
                      phase=phase_dx, 
                      local_beta_function=beta_x)
damper_y = TransverseDamper(dampingrate_x=0, dampingrate_y=damping_time_y,
                      phase=phase_dy, 
                      local_beta_function=beta_y)


#########
# Track #
#########

# Use the particle monitor to only track chunks of turns, this helps to not overload the memory. Saves data at every chunk so it is available in the exit folder during simulation.

# elements = [arc, wake_field, damper_x, damper_y]
elements = [arc, wake_field]
line = xt.Line(elements=elements)
line.build_tracker()

line.configure_radiation(model='quantum')

#chunk_size = 10
#n_chunk = int(np.ceil(settings['n_turns']/chunk_size))

# The same notations again. 
damp_slice_flag_x = False
damp_slice_flag_y = False
damp_slice_n_turns = 100

# Declare all for the slice analysis
x_of_z = np.zeros((nslice, damp_slice_n_turns))
y_of_z = np.zeros((nslice, damp_slice_n_turns))
Nx_of_z = np.zeros((nslice, damp_slice_n_turns))
Ny_of_z = np.zeros((nslice, damp_slice_n_turns))

# I declared only this one as only 'fixed_cut' slicer is used here but is the same as in PyHT.
z_bin_centers = np.zeros((nslice,1))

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

for i in range(n_turns):
    
    line.track(particles)
    
    mean_x[i] = np.average(particles.x,axis=0)
    mean_y[i] = np.average(particles.y,axis=0)
    mean_z[i] = np.average(particles.zeta,axis=0)
    sigma_x[i] = np.std(particles.x,axis=0)
    sigma_y[i] = np.std(particles.y,axis=0)
    sigma_z[i] = np.std(particles.zeta,axis=0)
    sigma_e[i] = np.std(particles.delta,axis=0)
    mom_x[0,i] = mean_x[i]
    mom_y[0,i] = mean_y[i]
    mom_z[0,i] = mean_z[i]
    z_centred = particles.zeta-mean_z[i]
    z_centred_powered = z_centred
    for ii in range(1, max_mom_order+1):
        mom_x[ii,i] = np.average((particles.x*z_centred_powered),axis=0)
        mom_y[ii,i] = np.average((particles.y*z_centred_powered),axis=0)
        z_centred_powered = z_centred_powered*z_centred
        mom_z[ii,i] = np.average((z_centred_powered),axis=0)
        
    if damp_slice_flag_x == False and (np.abs(mean_x[i]) > 10*sigma_x[0] or 
                                         i > n_turns-damp_slice_n_turns):
        damp_slice_flag_x = True
        damp_slice_counter_x = 1
        index_x_Turn_record = i
        
    if damp_slice_flag_x == True and damp_slice_counter_x <= damp_slice_n_turns:
        # Remove if condition as it is always fixed_cuts
        z_bin_centers[:,0] = \
             plot_wake.slice_set_deque[0].z_centers
        x_of_z[:,damp_slice_counter_x-1] =  \
            plot_wake.slice_set_deque[0].mean_x
        Nx_of_z[:,damp_slice_counter_x-1] =  \
            plot_wake.slice_set_deque[0].n_macroparticles_per_slice
        damp_slice_counter_x = damp_slice_counter_x +1

    if damp_slice_flag_y == False and (np.abs(mean_y[i]) > 10*sigma_y[0] or 
                                         i > n_turns-damp_slice_n_turns):
        damp_slice_flag_y = True
        damp_slice_counter_y = 1
        index_y_Turn_record = i
    if damp_slice_flag_y == True and damp_slice_counter_y <= damp_slice_n_turns:
        z_bin_centers[:,0] = \
                           plot_wake.slice_set_deque[0].z_centers
        y_of_z[:,damp_slice_counter_y-1] =  \
            plot_wake.slice_set_deque[0].mean_y
        Ny_of_z[:,damp_slice_counter_y-1] =  \
            plot_wake.slice_set_deque[0].n_macroparticles_per_slice
        damp_slice_counter_y = damp_slice_counter_y +1

#******************************************************************************************
    # You can keep this to have still the updated data while the simulation is running.
    
    if i%1000 == 0:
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

        # Uncomment this to save data wherever you prefer
        
        #with open(XFILENAMEX,'wb') as myFilez:
        #np.savez_compressed(myFilez, y_of_z=y_of_z, Ny_of_z=Ny_of_z)
        #os.system(f'xrdcp -f {XFILENAMEX} {XEOSOUTPUTPATHX}')

        #with open(XFILENAMEX,'wb') as myFilez:
        #np.savez_compressed(myFilez, x_of_z=x_of_z, Nx_of_z=Nx_of_z)
        #os.system(f'xrdcp -f {XFILENAMEX} {XEOSOUTPUTPATHX}')

        #with open(XFILENAMEX,'wb') as myFilez:
        #np.savez_compressed(myFilez, z_bin_centers=z_bin_centers)
        #os.system(f'xrdcp -f {XFILENAMEX} {XEOSOUTPUTPATHX}')
        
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

with open(slice_z_centre,'wb') as myFile_sz:
    np.savez_compressed(myFile_sz, z_bin_centers=z_bin_centers)
os.system(f'xrdcp -f {slice_z_centre} {eos_output_slices_z}')

with open(slice_analysis_x,'wb') as myFile_sx:
    np.savez_compressed(myFile_sx, x_of_z=x_of_z, Nx_of_z=Nx_of_z)
os.system(f'xrdcp -f {slice_analysis_x} {eos_output_slices_x}')

with open(slice_analysis_y,'wb') as myFile_sy:
    np.savez_compressed(myFile_sy, y_of_z=y_of_z, Ny_of_z=Ny_of_z)
os.system(f'xrdcp -f {slice_analysis_y} {eos_output_slices_y}')

