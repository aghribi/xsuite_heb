#!/usr/bin/env python
# coding: utf-8
# To convert: $jupyter nbconvert main_OneTurnMatrix_newMethod-SR-Wake.ipynb --to python
# or $jupyter nbconvert /eos/project-f/fcc-ee-ce/Ali/Code/main_OneTurnMatrix_newMethod-SR-Wake.ipynb --to python

from classes.Global_imports import *
from classes.Lattice import LATTICE
from classes.Beam import BEAM, BEAM_Parameters
from classes.Collective import WAKES, SynchrotronRadiation#, IBS 
from classes.save_phase import SavePhaseMonitor
from classes.postpro import Postprocessing as pst
import time, sys
from datetime import datetime
import tqdm


def main():
    ###############################
    # Enable pyheadtail interface #
    ###############################
    xp.enable_pyheadtail_interface()
    plt.close('all')

    #####################
    # Simulation inputs #
    #####################
    

    try:
        bunch_intensity= int(float(sys.argv[1]))
        number_of_particles = int(float(sys.argv[2]))
        num_turns = int(float(sys.argv[3]))
        mode = sys.argv[4]
        device = sys.argv[5]
    except:
        bunch_intensity= 1.55e7
        number_of_particles = int(1e5)
        num_turns = int(1e5)
        mode = "inj90"
        device = "CPU"  # CPU or GPU should be in capital letter
        print("There is a problem with inputs or No arguments have been set, continuing with defaults")
    
    h_rf = 121649 * 2
    beam_params = BEAM_Parameters(mode=mode, h_rf=h_rf)
    E0 = physical_constants["electron mass energy equivalent in MeV"][0]*1e6
    gamma = 1 + beam_params.Etot / E0
    

    parent_Res_path = f'../Results/Bunch_intensity_{bunch_intensity:.2e}'

    if os.path.exists(parent_Res_path):
        import shutil
        shutil.rmtree(parent_Res_path)
        print(f"The existing directory for bunch intensity {bunch_intensity:.2e} has been successfully removed.")
        
        
    if not os.path.exists(parent_Res_path):
        os.mkdir(parent_Res_path)
        os.mkdir(parent_Res_path+'/Outputs')
        os.mkdir(parent_Res_path+'/x_moments')
        os.mkdir(parent_Res_path+'/y_moments')
        os.mkdir(parent_Res_path+'/z_moments')
        print(f"New directories for bunch intensity {bunch_intensity:.2e} has been successfully created.")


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
    # lat = LATTICE(seq_name=seq_name, context=context,
    #               RF_info=RF_info, path=path_JSon,
    #               gamma=gamma, qx=beam_params.Q_x, qy=beam_params.Q_y)
    # # lat.test_line = True
    # lat.is_json = True
    # # lat.is_seq = True
    # line = lat.line
    # lat.RF_ON = True
    # tw = line.twiss()#method="4d")#eneloss_and_damping=True)
    # # line.use_simple_bends = True
    # print(beam_params.Qs)
    R = beam_params.length / (2 * np.pi)
    # #####################################
    beta_s = beam_params.Qs * (R * beam_params.eta) #TODO: correct it
    #####################################
    smooth_beta_x = R / beam_params.Q_x
    smooth_beta_y = R / beam_params.Q_y

    # from Gianni file, no calculation has been done. # TODO: check these


    damping_rate_x = 2 / beam_params.damping_time_x_turns 
    damping_rate_y = 2 / beam_params.damping_time_y_turns 
    damping_rate_s = 2 /beam_params.damping_time_z_turns 

    gauss_noise_ampl_delta = beam_params.emit_eq*damping_rate_s/beta_s

    # print(damping_rate_x, damping_rate_y, damping_rate_s)
    equ_emit_x = beam_params.epsnx_eq / gamma
    equ_emit_y = beam_params.epsny_eq / gamma
    
    
    # equ_length = 3.5e-3  
    # equ_delta = 3.8e-4
    # beta_s = equ_length / equ_delta
    # equ_emit_s = equ_length * equ_delta


    longitudinal_mode = 'nonlinear'  # 'nonlinear'`` or ``'linear_fixed_rf' or linear_fixed_qs
    
    arc = xt.LineSegmentMap(
        _context=context,
        length = beam_params.length,
        alfx = 0, 
        betx = smooth_beta_x,
        alfy = 0, 
        bety = smooth_beta_y,
        dx = 0, 
        dy = 0,
        dpx = 0, 
        dpy = 0, 
        qx = beam_params.Q_x,
        qy = beam_params.Q_y,          
        damping_rate_x=damping_rate_x,
        damping_rate_y=damping_rate_y,
        damping_rate_s=damping_rate_s,
        equ_emit_x = equ_emit_x,
        equ_emit_y = equ_emit_y,
        # equ_emit_s=equ_emit_s,
        detx_x=0.0,
        detx_y=0.0,
        dety_y=0.0,
        dety_x=0.0,
        energy_ref_increment=0.0,
        energy_increment=0,
        longitudinal_mode = longitudinal_mode,
        # following settings :=> Only used if longitudinal_mode`` is ``'nonlinear'`` or ``'linear_fixed_rf'``. 
        qs = beam_params.Qs if longitudinal_mode == 'linear_fixed_qs' else None,         
        bets=beta_s if longitudinal_mode == 'linear_fixed_qs' else None, 
        momentum_compaction_factor = beam_params.alpha, 
        voltage_rf = beam_params.V_RF,
        frequency_rf = beam_params.freq,
        lag_rf =beam_params.lag,
    )
    # print("creating line #########################################")
    line = xt.Line(elements=[
        arc,
    ])
    # import pdb;pdb.set_trace()
    line.build_tracker(_context=context)
    line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=gamma)
    arc.uncorrelated_gauss_noise = False   # Because quantum flactuation in the Line, TWISS and Beam have some problem, So we should turn it of for them.

    tw = line.twiss()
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
    part._init_random_number_generator()  # it seems we need it or the simulation will tr somewhere

    arc.uncorrelated_gauss_noise = True

    # ############################ #
    #          Wakefield           #
    # ############################ #
    path="../Input_data/Wake"
    wake = WAKES(line, tw, ID= bunch_intensity, limit_z=7*beam_params.sigma_z, path_to_wake=path)
    wake.create_wake = True
    wake.use_wake = False
    if wake.use_wake:
        line.build_tracker(_context=context)

    # ############################ #
    #             IBS              #
    # ############################ #

    # TODO: The IBS module is not working properly. Work in progress

    # IBS instance
    # IB = IBS(line, twiss=twiss_wo, IBS_steps=50, mode='simple')   # WORK iN progress
    # IB.add_IBS = True # #TODO: complete the module
    # if IB.add_IBS:
    #     line.tracker = xt.Tracker(line=line, _context=context)



    # ------------------------------------------ #
    #                  plot BEAM                 #
    # ------------------------------------------ #
    def plt_his(X:np.array, title:str)-> None:
        path_to_hist = os.path.join(parent_Res_path, 'init_bunch_distribution')
        if not os.path.exists(path_to_hist):
            os.mkdir(path_to_hist)
        plt.close('all')
        counts, bins = np.histogram(X, bins=500)
        plt.stairs(counts, bins)
        plt.hist(bins[:-1], bins, weights=counts)
        plt.title(title)
        plt.savefig(os.path.join(path_to_hist,f'{title}.png'))
        
    if device == "CPU":
        plt_his(part.y, title="y")
        plt_his(part.x, title="x")
    else:
        plt_his(part.copy(_context=xo.ContextCpu()).x, title=" x GPU")
        plt_his(part.copy(_context=xo.ContextCpu()).y, title=" y GPU")

    phaseM = xp.PhaseMonitor(line=line, num_particles=number_of_particles, twiss=tw)
    x = np.zeros(num_turns)
    y = np.zeros(num_turns)
    z = np.zeros((num_turns, 2), dtype=np.float128)

    px = np.zeros(num_turns)
    py = np.zeros(num_turns)
    pz = np.zeros((num_turns, 2), dtype=np.float128)

    eps_x = np.zeros(num_turns)
    eps_y = np.zeros(num_turns)
    eps_z = np.zeros(num_turns)

    sigma_z = np.zeros(num_turns)
    delta_e = np.zeros(num_turns)
    sigma_x = np.zeros(num_turns)
    sigma_y = np.zeros(num_turns)

    #### Based on Mauro's Main_FILE #####
    # Initialization
    max_mom_order = 10

    mean_x = np.zeros(num_turns+1)
    mean_y = np.zeros(num_turns+1)
    mean_z = np.zeros(num_turns+1)
    sigma_x= np.zeros(num_turns+1)
    sigma_y = np.zeros(num_turns+1)
    sigma_z = np.zeros(num_turns+1)
    mean_xp= np.zeros(num_turns+1)
    mean_yp = np.zeros(num_turns+1)
    mean_dp = np.zeros(num_turns+1)
    sigma_xp = np.zeros(num_turns+1)
    sigma_yp = np.zeros(num_turns+1)
    sigma_dp = np.zeros(num_turns+1)
    mom_x = np.zeros((max_mom_order+1, num_turns+1))
    mom_y = np.zeros((max_mom_order+1, num_turns+1))
    mom_z = np.zeros((max_mom_order+1, num_turns+1))


    sv = SavePhaseMonitor()
    # ========================================== #
    #                   TRACKING                 #
    # ========================================== #
    # line.tracker.optimize_for_tracking()   # This one doesn't work with collective effects

    start = time.time()
    for turn in tqdm(range(num_turns)):
        # print on Console
        if turn == 0 or not (turn+1) % 5000:
            now = datetime.now()
            current_time = now.strftime("%H:%M:%S")
            print(f"run ----- > {turn+1:{6}}/{num_turns}. -----> time: {current_time}")
            pst.plot_turn(turn, os.path.join(parent_Res_path, 'Outputs'), bunch_intensity,  sigma_z, sigma_dp, sigma_x, sigma_y, sigma_xp, sigma_yp)
        phaseM.measure(particles=part) # This command requires lots of Hard disk space. Not recommended here. 
        
        if not device=='CPU':
            part0 = part.copy(_context=xo.ContextCpu())
        else:
            # print("Divice is CPU")
            part0 = part
        
        sigma_z[turn], sigma_dp[turn], sigma_x[turn], sigma_y[turn], sigma_xp[turn], sigma_yp[turn] = pst.RMS(part0)
        eps_x[turn], eps_y[turn] = pst.emittance(part0, alpha_x=0, alpha_y=0, beta_x=smooth_beta_x,
                                    beta_y=smooth_beta_y)
        pst.Average(bunch=part0, turn=turn, mean_z=mean_z, mean_dp=mean_dp, mean_x=mean_x, mean_y=mean_y, 
                    mean_xp=mean_xp, mean_yp=mean_yp)
        pst.compute_moment(part0, turn, max_mom_order, mom_x, mom_y, mom_z, mean_x, mean_y, mean_z)
        
        line.track(part)#, turn_by_turn_monitor=True)
        # wake.wakefield.track(part)

    qx = np.mean(phaseM.qx, axis=0)   # calculating mean value of qx of the bunch per turn
    qy = np.mean(phaseM.qy, axis=0)
    qs = phaseM.twiss.qs
    sv.dump_data(bunch=part0, beam_params=beam_params, path_to_file=os.path.join(parent_Res_path, 'Statistics'))
    sv.dump_data_means(number_of_particles,
                        parent_Res_path,
                        mom_x, mom_y, mom_z,
                        qx, qy, qs,
                        mean_x,mean_y,mean_z,
                        mean_xp,mean_yp,mean_dp,
                        sigma_x,sigma_y,sigma_z,
                        sigma_xp,sigma_yp,sigma_dp,
                        eps_x*gamma, eps_y*gamma)

    wake_files = glob("../Input_data/Wake/weighted_wake_*")
    for item in wake_files:
        os.remove(item)
    print(f"Run for {number_of_particles:0.2e} particles and {num_turns:0.0f} turns has been finished in: {(time.time()-start)/60:0.1f} min ")

if __name__ == '__main__':
    main()

