from Global import *


def plt_setting():
    if __name__ == "__main__":
        import matplotlib.pyplot as plt
    else:
        import matplotlib as mpl
        mpl.use('Agg')
        import matplotlib.pyplot as plt

    MEDIUM_SIZE = 20
    plt.rc('font', size=MEDIUM_SIZE)
    plt.rc('axes', titlesize=MEDIUM_SIZE)
    plt.rc('axes', labelsize=MEDIUM_SIZE)
    plt.rc('xtick', labelsize=MEDIUM_SIZE)
    plt.rc('ytick', labelsize=MEDIUM_SIZE)
    plt.rc('legend', fontsize=18)
    # plt.rc('figure', titlesize = MEDIUM_SIZE)
    plt.rc('lines', linewidth=4)
    return plt


def generate_6D_Gaussian_bunch(n_macroparticles, n_particle, epsn_x, epsn_y, sigma_z, rfbucket, transverse_map, eq_sig_dp):
    if longitudinal_mode == "linear":
        check_inside_bucket = lambda z, dp: np.array(len(z) * [True])
    elif longitudinal_mode == "non-linear":
        check_inside_bucket = rfbucket.make_is_accepted(margin=0.05)
    else:
        raise NotImplementedError("Something wrong with longitudinal_mode")

    epsx_geo = epsn_x / betagamma
    epsy_geo = epsn_y / betagamma

    injection_optics = transverse_map.get_injection_optics()

    bunch = generators.ParticleGenerator(
        macroparticlenumber=n_macroparticles,
        intensity=n_particle,
        charge=e,
        mass=m_e,
        circumference=circumference,
        gamma=gamma,
        distribution_x=generators.gaussian2D(epsx_geo),
        alpha_x=injection_optics["alpha_x"],
        beta_x=injection_optics["beta_x"],
        D_x=injection_optics["D_x"],
        distribution_y=generators.gaussian2D(epsy_geo),
        alpha_y=injection_optics["alpha_y"],
        beta_y=injection_optics["beta_y"],
        D_y=injection_optics["D_y"],
        distribution_z=generators.cut_distribution(
            generators.gaussian2D_asymmetrical(sigma_u=sigma_z, sigma_up=eq_sig_dp),
            is_accepted=check_inside_bucket,
        ),
    ).generate()

    return bunch


def make_one_turn_map(transverse_map, s, longitudinal_map,
                      SynchrotronRadiationLong, SynchrotronRadiationTrans, Lwake_fields, Twake_fields):
    one_turn_map = []

    for tr_ele, ele_len in zip(transverse_map, np.diff(s)):
        one_turn_map.append(tr_ele)
        if Twake_fields:
            one_turn_map.append(Twake_fields)

    one_turn_map.append(longitudinal_map)
    one_turn_map.append(SynchrotronRadiationLong)
    one_turn_map.append(SynchrotronRadiationTrans)
    if Lwake_fields:
        one_turn_map.append(Lwake_fields)
    return one_turn_map


def plot_hist(bunch, plot_wake, fig_directory, i_turn):
    plt = plt_setting()
    # phasespaces zdp, xxp, yyp
    plt.clf()
    nbins = 500
    H, xedges, yedges = np.histogram2d(bunch.z * 1e3, bunch.dp * 1e2, bins=nbins)
    H = np.rot90(H)
    H = np.flipud(H)
    Hmasked = np.ma.masked_where(H == 0, H)
    plt.pcolormesh(xedges, yedges, Hmasked)
    cbar = plt.colorbar()
    plt.xlabel('z [mm]')
    plt.ylabel('dp [%]')
    plt.axvline(plot_wake.slice_set_deque[0].z_cut_tail * 1e3, color='k')
    plt.axvline(plot_wake.slice_set_deque[0].z_cut_head * 1e3, color='k')
    plt.xlim(np.min(bunch.z) * 1e3, np.max(bunch.z) * 1e3)
    plt.title('Turn ' + str(i_turn))
    plt.savefig(fig_directory + 'phasespaces_zdp/phase_space_' + str(i_turn) + '.png',
                bbox_inches='tight')

    plt.clf()
    nbins = 500
    filter_not_nan = np.where((~np.isnan(bunch.x)) & (~np.isnan(bunch.xp)))[0]
    if len(filter_not_nan) > 0:
        H, xedges, yedges = np.histogram2d(bunch.x[filter_not_nan] * 1e6, bunch.xp[filter_not_nan] * 1e9, bins=nbins)
        H = np.rot90(H)
        H = np.flipud(H)
        Hmasked = np.ma.masked_where(H == 0, H)
        plt.pcolormesh(xedges, yedges, Hmasked)
        cbar = plt.colorbar()
        plt.xlabel('x [um]')
        plt.ylabel('xp [nrad]')
        plt.title('Turn ' + str(i_turn))
        plt.savefig(fig_directory + 'phasespaces_xxp/phase_space_' + str(i_turn) + '.png',
                    bbox_inches='tight')

    plt.clf()
    nbins = 500
    filter_not_nany = np.where((~np.isnan(bunch.y)) & (~np.isnan(bunch.yp)))[0]
    if len(filter_not_nany) > 0:
        H, xedges, yedges = np.histogram2d(bunch.y[filter_not_nany] * 1e6, bunch.yp[filter_not_nany] * 1e9, bins=nbins)
        H = np.rot90(H)
        H = np.flipud(H)
        Hmasked = np.ma.masked_where(H == 0, H)
        plt.pcolormesh(xedges, yedges, Hmasked)
        cbar = plt.colorbar()
        plt.xlabel('y [um]')
        plt.ylabel('yp [nrad]')
        plt.title('Turn ' + str(i_turn))
        plt.savefig(fig_directory + 'phasespaces_yyp/phase_space_' + str(i_turn) + '.png',
                    bbox_inches='tight')

    # x profile
    plt.clf()
    if len(filter_not_nan) > 0:
        hist_x, bin_edges_x = np.histogram(bunch.x, bins=n_slices,
                                           range=(np.min(bunch.x), np.max(bunch.x)))
        bin_centers_x = (bin_edges_x[:-1] + bin_edges_x[1:]) / 2
        plt.plot(bin_centers_x * 1e6, hist_x)
        plt.xlabel('x [um]')
        plt.ylabel('x profile [# macroparticles]')
        plt.title('Turn ' + str(i_turn))
        plt.savefig(fig_directory + 'profile_x/profile_x_' + str(i_turn) + '.png',
                    bbox_inches='tight')

    # y profile
    plt.clf()
    if len(filter_not_nany) > 0:
        hist_y, bin_edges_y = np.histogram(bunch.y, bins=n_slices,
                                           range=(np.min(bunch.y), np.max(bunch.y)))
        bin_centers_y = (bin_edges_y[:-1] + bin_edges_y[1:]) / 2
        plt.plot(bin_centers_y * 1e6, hist_y)
        plt.xlabel('y [um]')
        plt.ylabel('y profile [# macroparticles]')
        plt.title('Turn ' + str(i_turn))
        plt.savefig(fig_directory + 'profile_y/profile_y_' + str(i_turn) + '.png',
                    bbox_inches='tight')


def plot(array, normalised_factor, linestyle, color, xlabel, ylabel, name):
    plt = plt_setting()
    plt.clf()
    plt.plot(array * normalised_factor, linestyle=linestyle, color=color)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.savefig(name, bbox_inches='tight')

def run(n_particles, n_turns, parent_fig_directory):
    
    # ======== #
    # Folders #
    # ======== #
    fig_directory = parent_fig_directory + '/'+str(n_particles/1e10)+'e10/'  
    delete_folder = False
    if os.path.exists(fig_directory) and delete_folder:    
        shutil.rmtree(fig_directory)
        os.makedirs(fig_directory)
    folders_names = ['', 'phasespaces_xxp', 'phasespaces_yyp', 'phasespaces_zdp',
                     'profile_x', 'profile_y'
                     ]
    for i in folders_names:
        try:
            os.makedirs(fig_directory+i)
        except:
            pass 
    # copy2('MAIN_FILE.py', fig_directory)


    # ======== #
    #   MAPS   #
    # ======== #

    # TRANSVERSE MAP
    s = np.arange(0, n_segments + 1) * circumference / n_segments
    alpha_x = alpha_x_inj * np.ones(n_segments)
    beta_x = beta_x_inj * np.ones(n_segments)
    D_x = D_x_inj * np.ones(n_segments)
    alpha_y = alpha_y_inj * np.ones(n_segments)
    beta_y = beta_y_inj * np.ones(n_segments)
    D_y = D_y_inj * np.ones(n_segments)

    transverse_map = TransverseMap(
        s, alpha_x, beta_x, D_x, alpha_y, beta_y, D_y, Q_x, Q_y)

   # LONGITUDINAL MAP
    
    # longitudinal_map = LinearMap([alpha], circumference, Q_s)
    longitudinal_map = RFSystems(
        circumference=circumference, harmonic_list=[h_RF],
        voltage_list=[V_RF], phi_offset_list=[dphi_RF],
        alpha_array=[alpha], gamma_reference=gamma,
        p_increment=p_increment,
        D_x=[0], D_y=[0], mass=m_e, charge=e )

    
    ## EVALUATE NEW STABLE PHASE DUE TO ENERGY LOST BY SR
    
    phi_s = np.arcsin(E_loss/longitudinal_map.voltages[0])
    z_s = circumference*phi_s/(2*np.pi*longitudinal_map.harmonics[0])
    rfbucket=longitudinal_map.get_bucket(gamma=gamma, mass=mass, charge=charge)
    Q_s_corrected = rfbucket.Q_s*np.sqrt(np.cos(phi_s))
    
    ## COMPUTE EQUIVALENT BENDING RADIUS AND STATIC PARAMETERS
    
    Cq = 55.0 * hbar / (32.0 * np.sqrt(3.0) * mass * c)
    rho = e**5*energy**4/(3*epsilon_0*mass**4*c**8*E_loss)
    I2 = 2.0 * np.pi / rho     
    I3 = 2.0 * np.pi / rho**2.0
    I4 = circumference * alpha / rho**2.0
    
    ## SYNCHROTRON RADIATION LONGITUDINAL
    
    damping_time_z_turns = 2*energy*I2/((2*I2+I4)*E_loss) 
    eq_sig_dp = np.sqrt( Cq * gamma**2.0 * I3 / (2.0*I2+I4) ) / beta**2.0
    SynchrotronRadiationLong = SynchrotronRadiationLongitudinal(
        eq_sig_dp=eq_sig_dp, damping_time_z_turns=damping_time_z_turns, 
        E_loss_eV=E_loss)
    
    ## SYNCHROTRON RADIATION TRANSVERSE
    
    damping_time_x_turns = 2*energy*I2/((I2-I4)*E_loss)
    damping_time_y_turns = 2*energy*I2/(I2*E_loss)
    SynchrotronRadiationTrans = SynchrotronRadiationTransverse(
            eq_emit_x=eq_emit_x, eq_emit_y=eq_emit_y, 
        damping_time_x_turns=damping_time_x_turns, 
        damping_time_y_turns=damping_time_y_turns, 
        beta_x=transverse_map.beta_x[-1], 
        beta_y=transverse_map.beta_y[-1])
    
    ## INITIAL BEAM PARAMETERS
    
    sigma_z = abs_eta * circumference * eq_sig_dp / (2*np.pi*Q_s_corrected)
    epsn_x = eq_emit_x
    epsn_y = eq_emit_y


    bunch = generate_6D_Gaussian_bunch(
                    n_macroparticles, n_particles, 
                    epsn_x, epsn_y, sigma_z, rfbucket, transverse_map, eq_sig_dp)
    bunch.z += z_s
        
        
    ## CREATE BEAM SLICER
    
    if slicing_mode == 'from_first_to_last_particles':
        slicer = UniformBinSlicer(n_slices)
        initial_cut_tail_z = np.min(bunch.z) 
        initial_cut_head_z = np.max(bunch.z)
    elif slicing_mode == 'fixed_cuts':
        initial_cut_tail_z = np.min(bunch.z) - fixed_cuts_perc_min_max*(np.max(bunch.z)-np.min(bunch.z))
        initial_cut_head_z = np.max(bunch.z) + fixed_cuts_perc_min_max*(np.max(bunch.z)-np.min(bunch.z))
        slicer = UniformBinSlicer(n_slices, z_cuts=(initial_cut_tail_z,initial_cut_head_z))
    
    ## CREATE WAKE
    
    use_long_wake = True
    use_transv_wakeX = True
    use_transv_wakeY = True
    
    # CREATE LONGITUDINAL WAKE
    if use_long_wake:
        list_of_Lwake_sources = []
        L_wakefile_columns = ['time', 'longitudinal']
        L_wake_table = WakeTable('wake_long_PyHT.txt', L_wakefile_columns)
        list_of_Lwake_sources.append(L_wake_table)
        # TOTAL WAKE
        Lwake_fields = WakeField(slicer, *list_of_Lwake_sources)
        plot_wake = Lwake_fields
    else:
        # TOTAL WAKE
        Lwake_fields = False
    
   # CREATE TRANSVERSE WAKE
    if use_transv_wakeX or use_transv_wakeY:
        list_of_Twake_sources = []

        if use_transv_wakeX:
            T_wakefile_columns_x = ['time', 'dipole_x']
            T_wake_table_x = WakeTable('wake_transv_X_PyHT.txt', T_wakefile_columns_x)
            list_of_Twake_sources.append(T_wake_table_x)

        if use_transv_wakeY:
            T_wakefile_columns_y = ['time', 'dipole_y']
            T_wake_table_y = WakeTable('wake_transv_Y_PyHT.txt', T_wakefile_columns_y)
            list_of_Twake_sources.append(T_wake_table_y)
        # TOTAL WAKE
        Twake_fields = WakeField(slicer, *list_of_Twake_sources)
        plot_wake = Twake_fields
    else:
        # TOTAL WAKE
        Twake_fields = False

   # ONE TURN MAP
    one_turn_map = make_one_turn_map(
        transverse_map, s, longitudinal_map,  SynchrotronRadiationLong, SynchrotronRadiationTrans, 
        Lwake_fields, Twake_fields)
            
    ## DUMP DATA FUNCTION

    def dump_data():

        ## Save bunch coordinates to H5 file
        if save_bunch_at_end:
            hf_bunch = h5py.File(fig_directory + 'bunch_coordinates.h5', 'w')
            dset = hf_bunch.create_dataset('x', data=bunch.x)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('y', data=bunch.y)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('z', data=bunch.z)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('xp', data=bunch.xp)
            dset.attrs['Units'] = '[rad]'
            dset = hf_bunch.create_dataset('yp', data=bunch.yp)
            dset.attrs['Units'] = '[rad]'
            dset = hf_bunch.create_dataset('dp', data=bunch.dp)
            dset.attrs['Units'] = '[1]'
            hf_bunch.close()

        ## Save transverse moments to H5 file
        ## X plane
        hf_x_moments = h5py.File(parent_fig_directory + '/x_moments/x_moments' + str(n_particles / 1e10) + '.h5', 'w')
        dset = hf_x_moments.create_dataset('x_moments', data=mom_x)
        dset.attrs['Units'] = '<x> [m], <x*(z-<z>)> [m**2], ...'
        dset = hf_x_moments.create_dataset('n_particles', data=n_particles)
        dset.attrs['Units'] = '[1]'
        dset = hf_x_moments.create_dataset('Q_s', data=Q_s_corrected)
        dset.attrs['Units'] = '[1]'
        dset = hf_x_moments.create_dataset('Q_x', data=Q_x)
        dset.attrs['Units'] = '[1]'
        hf_x_moments.close()

        ## Save transverse moments to H5 file
        ## Y plane
        hf_y_moments = h5py.File(parent_fig_directory + '/y_moments/y_moments' + str(n_particles / 1e10) + '.h5', 'w')
        dset = hf_y_moments.create_dataset('y_moments', data=mom_y)
        dset.attrs['Units'] = '<y> [m], <y*(z-<z>)> [m**2], ...'
        dset = hf_y_moments.create_dataset('n_particles', data=n_particles)
        dset.attrs['Units'] = '[1]'
        dset = hf_y_moments.create_dataset('Q_s', data=Q_s_corrected)
        dset.attrs['Units'] = '[1]'
        dset = hf_y_moments.create_dataset('Q_y', data=Q_y)
        dset.attrs['Units'] = '[1]'
        hf_y_moments.close()

        ## Save longitudinal moments to H5 file
        hf_z_moments = h5py.File(parent_fig_directory + '/z_moments/z_moments' + str(n_particles / 1e10) + '.h5', 'w')
        dset = hf_z_moments.create_dataset('z_moments', data=mom_z)
        dset.attrs['Units'] = '<z> [m], <(z-<z>)**2> [m**2], ...'
        dset = hf_z_moments.create_dataset('n_particles', data=n_particles)
        dset.attrs['Units'] = '[1]'
        dset = hf_z_moments.create_dataset('Q_s', data=Q_s_corrected)
        dset.attrs['Units'] = '[1]'
        hf_z_moments.close()

        ## Save statistics and parameters to H5 file
        hf_ss = h5py.File(fig_directory + 'statistics_and_parameters.h5', 'w')
        dset = hf_ss.create_dataset('mean_x_array', data=mean_x_array * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('mean_y_array', data=mean_y_array * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('mean_z_array', data=mean_z_array * 1e3)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('mean_xp_array', data=mean_xp_array * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('mean_yp_array', data=mean_yp_array * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('mean_dp_array', data=mean_dp_array * 1e2)
        dset.attrs['Units'] = '[%]'
        dset = hf_ss.create_dataset('sigma_x_array', data=sigma_x_array * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('sigma_y_array', data=sigma_y_array * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('sigma_z_array', data=sigma_z_array * 1e3)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('sigma_xp_array', data=sigma_xp_array * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('sigma_yp_array', data=sigma_yp_array * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('sigma_dp_array', data=sigma_dp_array * 1e2)
        dset.attrs['Units'] = '[%]'
        dset = hf_ss.create_dataset('alpha', data=alpha)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('energy', data=energy * 1e-9)
        dset.attrs['Units'] = '[GeV]'
        dset = hf_ss.create_dataset('Q_x', data=Q_x)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('Q_y', data=Q_y)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('Q_s', data=Q_s_corrected)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('gamma rel', data=gamma)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('V_RF', data=V_RF * 1e-6)
        dset.attrs['Units'] = '[MeV]'
        dset = hf_ss.create_dataset('n_turns', data=n_turns)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('n_particles', data=n_particles / 1e10)
        dset.attrs['Units'] = '[1e10]'
        dset = hf_ss.create_dataset('n_macroparticles', data=n_macroparticles)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('n_slices', data=n_slices)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('initial z-bin length', data=
        (initial_cut_head_z - initial_cut_tail_z) * 1e3 / n_slices)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('final z-bin length', data=
        (plot_wake.slice_set_deque[0].z_cut_head -
         plot_wake.slice_set_deque[0].z_cut_tail) * 1e3 / n_slices)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('slicing_mode', data=slicing_mode)
        dset.attrs['Units'] = 'string'
        dset = hf_ss.create_dataset('E_loss', data=E_loss * 1e-6)
        dset.attrs['Units'] = '[MeV]'
        dset = hf_ss.create_dataset('epsn_x', data=epsn_x * 1e12)
        dset.attrs['Units'] = '[pm rad]'
        dset = hf_ss.create_dataset('epsn_y', data=epsn_y * 1e12)
        dset.attrs['Units'] = '[pm rad]'
        dset = hf_ss.create_dataset('sigma_z', data=sigma_z * 1e3)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('damping_time_x_turns', data=damping_time_x_turns)
        dset.attrs['Units'] = '[# turns]'
        dset = hf_ss.create_dataset('damping_time_y_turns', data=damping_time_y_turns)
        dset.attrs['Units'] = '[# turns]'
        dset = hf_ss.create_dataset('damping_time_z_turns', data=damping_time_z_turns)
        dset.attrs['Units'] = '[# turns]'
        dset = hf_ss.create_dataset('eq_emit_x', data=eq_emit_x * 1e12)
        dset.attrs['Units'] = '[pm rad]'
        dset = hf_ss.create_dataset('eq_emit_y', data=eq_emit_y * 1e12)
        dset.attrs['Units'] = '[pm rad]'
        dset = hf_ss.create_dataset('eq_sig_dp', data=eq_sig_dp * 1e2)
        dset.attrs['Units'] = '[%]'
        dset = hf_ss.create_dataset('z_bin_centers', data=z_bin_centers)
        dset.attrs['Units'] = 'z [m]'
        dset = hf_ss.create_dataset('x_of_z', data=x_of_z)
        dset.attrs['Units'] = 'x(z) [m]'
        dset = hf_ss.create_dataset('Nx_of_z', data=Nx_of_z)
        dset.attrs['Units'] = 'N(z) [1]'
        dset = hf_ss.create_dataset('index_x_Turn_record', data=index_x_Turn_record)
        dset.attrs['Units'] = 'N(z) [1]'
        dset = hf_ss.create_dataset('y_of_z', data=y_of_z)
        dset.attrs['Units'] = 'y(z) [m]'
        dset = hf_ss.create_dataset('Ny_of_z', data=Ny_of_z)
        dset.attrs['Units'] = 'N(z) [1]'
        dset = hf_ss.create_dataset('index_y_Turn_record', data=index_y_Turn_record)
        dset.attrs['Units'] = 'N(z) [1]'
        hf_ss.close()
        
    ## STATISTICS AT TURN 0
    
    # Initialization
    mean_x_array = np.zeros(n_turns+1)
    mean_y_array = np.zeros(n_turns+1)
    mean_z_array = np.zeros(n_turns+1)
    sigma_x_array = np.zeros(n_turns+1)
    sigma_y_array = np.zeros(n_turns+1)
    sigma_z_array = np.zeros(n_turns+1)
    mean_xp_array = np.zeros(n_turns+1)
    mean_yp_array = np.zeros(n_turns+1)
    mean_dp_array = np.zeros(n_turns+1)
    sigma_xp_array = np.zeros(n_turns+1)
    sigma_yp_array = np.zeros(n_turns+1)
    sigma_dp_array = np.zeros(n_turns+1)
    mom_x = np.zeros((max_x_mom_order+1, n_turns+1))
    mom_y = np.zeros((max_y_mom_order+1, n_turns+1))
    mom_z = np.zeros((max_z_mom_order+1, n_turns+1))
    if slicing_mode == 'fixed_cuts':
        z_bin_centers = np.zeros((n_slices, 1))
    elif slicing_mode == 'from_first_to_last_particles':
        z_bin_centers = np.zeros((n_slices, damp_slice_n_turns))
    x_of_z = np.zeros((n_slices, damp_slice_n_turns))
    y_of_z = np.zeros((n_slices, damp_slice_n_turns))
    Nx_of_z = np.zeros((n_slices, damp_slice_n_turns))
    Ny_of_z = np.zeros((n_slices, damp_slice_n_turns))
    
    # Setting zero element
    mean_x_array[0] = bunch.mean_x()
    mean_y_array[0] = bunch.mean_y()
    mean_z_array[0] = bunch.mean_z()
    sigma_x_array[0] = bunch.sigma_x()
    sigma_y_array[0] = bunch.sigma_y()
    sigma_z_array[0] = bunch.sigma_z()
    mean_xp_array[0] = bunch.mean_xp()
    mean_yp_array[0] = bunch.mean_yp()
    mean_dp_array[0] = bunch.mean_dp()
    sigma_xp_array[0] = bunch.sigma_xp()
    sigma_yp_array[0] = bunch.sigma_yp()
    sigma_dp_array[0] = bunch.sigma_dp()

    mom_x[0, 0] = mean_x_array[0]
    mom_y[0, 0] = mean_y_array[0]
    mom_z[0, 0] = mean_z_array[0]
    z_centred = bunch.z-mean_z_array[0]
    z_centred_powered = z_centred

    for ii in range(1, max_x_mom_order+1):
        mom_x[ii, 0] = np.mean(bunch.x*z_centred_powered)
        z_centred_powered = z_centred_powered*z_centred

    for ii in range(1, max_y_mom_order+1):
        mom_y[ii, 0] = np.mean(bunch.y*z_centred_powered)
        z_centred_powered = z_centred_powered*z_centred

    z_centred_powered = z_centred
    for ii in range(1, max_z_mom_order+1):
        z_centred_powered = z_centred_powered*z_centred
        mom_z[ii, 0] = np.mean(z_centred_powered)
    
    damp_slice_flag_x = False
    damp_slice_flag_y = False
        
    ## TRACKING 
    
    for i_turn in range(1, n_turns+1):
        
        if __name__ == "__main__": 
            print('Turn %d/%d'%(i_turn, n_turns))
        
        for m in one_turn_map:
            m.track(bunch)
        
        # Statistics computed each turn
        mean_x_array[i_turn] = bunch.mean_x()
        sigma_x_array[i_turn] = bunch.sigma_x()
        mean_z_array[i_turn] = bunch.mean_z()
        sigma_z_array[i_turn] = bunch.sigma_z()
        sigma_dp_array[i_turn] = bunch.sigma_dp()              
        mean_y_array[i_turn] = bunch.mean_y()  
        sigma_y_array[i_turn] = bunch.sigma_y()      
#        mean_xp_array[i_turn] = bunch.mean_xp()
#        mean_yp_array[i_turn] = bunch.mean_yp()
#        mean_dp_array[i_turn] = bunch.mean_dp()
#        sigma_xp_array[i_turn] = bunch.sigma_xp()
#        sigma_yp_array[i_turn] = bunch.sigma_yp()

        # Compute x moments
        if compute_x_moments:
           mom_x[0,i_turn] = mean_x_array[i_turn]
           z_centred = bunch.z-mean_z_array[i_turn]
           z_centred_powered = z_centred
           for ii in range(1, max_x_mom_order+1):
               mom_x[ii,i_turn] = np.mean(bunch.x*z_centred_powered)
               z_centred_powered = z_centred_powered*z_centred

        # Compute y moments
        if compute_y_moments:
           mom_y[0,i_turn] = mean_y_array[i_turn]
           z_centred = bunch.z-mean_z_array[i_turn]
           z_centred_powered = z_centred
           for ii in range(1, max_y_mom_order+1):
               mom_y[ii,i_turn] = np.mean(bunch.y*z_centred_powered)
               z_centred_powered = z_centred_powered*z_centred


        # Compute z moments
        if compute_z_moments:
           mom_z[0,i_turn] = mean_z_array[i_turn]
           z_centred = bunch.z-mean_z_array[i_turn]
           z_centred_powered = z_centred
           for ii in range(1, max_z_mom_order+1):
               z_centred_powered = z_centred_powered*z_centred
               mom_z[ii,i_turn] = np.mean(z_centred_powered)
               

        # Save x(z) only for n_turns_damp_slice turns starting when mean_x > 10*std_x_0
        if not damp_slice_flag_x and (np.abs(mean_x_array[i_turn]) > 10*sigma_x_array[0] or
                                         i_turn > n_turns-damp_slice_n_turns):
            damp_slice_flag_x = True
            damp_slice_counter_x = 1
            index_x_Turn_record = i_turn
        if damp_slice_flag_x and damp_slice_counter_x <= damp_slice_n_turns:
            if slicing_mode == 'fixed_cuts':
                z_bin_centers[:,0] = \
                     plot_wake.slice_set_deque[0].z_centers
            elif slicing_mode == 'from_first_to_last_particles':
                z_bin_centers[:,damp_slice_counter_x-1] = \
                     plot_wake.slice_set_deque[0].z_centers
            x_of_z[:,damp_slice_counter_x-1] =  \
                plot_wake.slice_set_deque[0].mean_x
            Nx_of_z[:,damp_slice_counter_x-1] =  \
                plot_wake.slice_set_deque[0].n_macroparticles_per_slice
            damp_slice_counter_x = damp_slice_counter_x +1

        # Save y(z) only for n_turns_damp_slice turns starting when mean_y > 10*std_y_0
        if damp_slice_flag_y == False and (np.abs(mean_y_array[i_turn]) > 10*sigma_y_array[0] or 
                                         i_turn > n_turns-damp_slice_n_turns):
            damp_slice_flag_y = True
            damp_slice_counter_y = 1
            index_y_Turn_record = i_turn
        if damp_slice_flag_y and damp_slice_counter_y <= damp_slice_n_turns:
            if slicing_mode == 'fixed_cuts':
                z_bin_centers[:,0] = \
                     plot_wake.slice_set_deque[0].z_centers
            elif slicing_mode == 'from_first_to_last_particles':
                z_bin_centers[:,damp_slice_counter_y-1] = \
                     plot_wake.slice_set_deque[0].z_centers
            y_of_z[:,damp_slice_counter_y-1] =  \
                plot_wake.slice_set_deque[0].mean_y
            Ny_of_z[:,damp_slice_counter_y-1] =  \
                plot_wake.slice_set_deque[0].n_macroparticles_per_slice
            damp_slice_counter_y = damp_slice_counter_y +1
            
        # Plots
        if not i_turn % plot_every or i_turn == n_turns or i_turn == 1 or \
                        (i_turn <= plot_every and i_turn%plot_every_finer == 0):
            # evolutions
            plot(mean_x_array[:i_turn+1], 1e6, '-.', 'b', 'time [# turns]', r'mean x $[\mu m]$', fig_directory+'mean_x.png')
            plot(mean_y_array[:i_turn+1], 1e6, '-.', 'b', 'time [# turns]', r'mean y $[\mu m]$', fig_directory+'mean_y.png')
            plot(mean_z_array[:i_turn+1], 1e3, '-.', 'b', 'time [# turns]', r'mean z $[\mu m]$', fig_directory+'mean_z.png')

            plot(mean_xp_array[:i_turn+1], 1e9, '-.', 'b', 'time [# turns]', 'mean xp [nrad]', fig_directory+'mean_xp.png')
            plot(mean_yp_array[:i_turn+1], 1e9, '-.', 'b', 'time [# turns]', 'mean yp [nrad]', fig_directory+'mean_yp.png')
            plot(mean_dp_array[:i_turn+1], 1e2, '-.', 'b', 'time [# turns]', 'mean dp [%]', fig_directory+'mean_dp.png')

            plot(sigma_x_array[:i_turn+1], 1e6, '-.', 'b', 'time [# turns]', r'$\sigma_x [\mu m]$', fig_directory+'sigma_x.png')
            plot(sigma_y_array[:i_turn+1], 1e6, '-.', 'b', 'time [# turns]', r'$\sigma_y [\mu m]$', fig_directory+'sigma_y.png')
            plot(sigma_z_array[:i_turn+1], 1e3, '-.', 'b', 'time [# turns]', r'$\sigma_z [mm]$', fig_directory+'sigma_z.png')

            plot(sigma_xp_array[:i_turn + 1], 1e9, '-.', 'b', 'time [# turns]', r'$\sigma_{xp} [nrad]$', fig_directory + 'sigma_xp.png')
            plot(sigma_yp_array[:i_turn + 1], 1e9, '-.', 'b', 'time [# turns]', r'$\sigma_{yp} [nrad]$', fig_directory + 'sigma_yp.png')
            plot(sigma_dp_array[:i_turn + 1], 1e2, '-.', 'b', 'time [# turns]', r'$\sigma_{dp} [%]$', fig_directory + 'sigma_dp.png')

            plot_hist(bunch, plot_wake, fig_directory, i_turn)

    dump_data()
    print('\nCOMPLETED!')

    
if __name__ == "__main__": 
    
    n_particles = 3e5
    n_turns = 10
    WRKDIR = '/home/rajabi/Desktop/PyH_FCCmain/mainRing'
    current_DIR = os.getcwd()
    if not current_DIR == WRKDIR:
        os.chdir(WRKDIR)
    res_dir= os.path.join(WRKDIR, 'Results')
    for item in ['x', 'y', 'z']:
        if not os.path.exists(res_dir + f"/{item}_moments"):
            os.makedirs(res_dir+f'/{item}_moments')

    run(n_particles, n_turns, res_dir)
