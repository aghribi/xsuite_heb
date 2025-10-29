from .Global_imports import xo, xt, xp, json, os, np, \
    sp, c, pi, e, m_e, hbar, epsilon_0, gen, fsolve, root


class BEAM:
    def __init__(self, context: xo, *args, **kwargs):
        self.context = context
        self._xsuite_beam = False
        self._PyHT_beam = False
        self._based_on_ref_particle = False
        self.args = args
        self.kwargs = kwargs
        self.line = self.kwargs["line"]
        self.particle = None
        self.distribution = self.kwargs["distribution"]
        self.twiss = kwargs["tw"]
        

    def xsuite_particle(self):
        n_part = self.kwargs["num_particles"]
        self.particle = xp.Particles(_context=self.context, mass0=xp.ELECTRON_MASS_EV, 
                                     q0=-1, p0c=self.kwargs['p0c'],
                                     x    =np.random.randn(n_part)*1e-3 + self.kwargs['x'],
                                     px   =np.random.randn(n_part)*1e-5 + self.kwargs['px'] ,
                                     y    =np.random.randn(n_part)*1e-3 + self.kwargs['y'],
                                     py   =np.random.randn(n_part)*1e-5 + self.kwargs['py'],
                                     zeta =np.random.randn(n_part)*3*self.kwargs['sigma_z'],
                                     delta=np.random.randn(n_part)*3*self.kwargs['sigma_e']
                                    )
        self.particle._init_random_number_generator()
    def xsuite_based_on_reference_particle(self):
        """
        based on distibution:
                A Gaussian distribution in (x, px);
                A pencil distribution in (y, py);
                A Gaussian distribution matched to the non-linear bucket in (zeta, delta).
        :return:
        a particle bunch
        """
        item = self.distribution.lower()
        num_particles = self.kwargs["num_particles"]

        if item == "pencil":
            pencil_cut_sigmas = 6.
            pencil_dr_sigmas = 0.7
            zeta, delta = xp.generate_longitudinal_coordinates(
                line=self.line,
                num_particles=num_particles, distribution='gaussian',
                sigma_z=10e-2)  # , line=self.kwargs["line"])
            x_in_sigmas, px_in_sigmas, r_points, theta_points = xp.generate_2D_pencil(
                num_particles=num_particles,
                pos_cut_sigmas=pencil_cut_sigmas,
                dr_sigmas=pencil_dr_sigmas,
                side='+-')
            y_in_sigmas, py_in_sigmas, r_points, theta_points = xp.generate_2D_pencil(
                num_particles=num_particles,
                pos_cut_sigmas=pencil_cut_sigmas,
                dr_sigmas=pencil_dr_sigmas,
                side='+-')
            self.particle = self.line.build_particles(
                zeta=zeta, delta=delta,
                x_norm=x_in_sigmas, px_norm=px_in_sigmas,
                y_norm=y_in_sigmas, py_norm=py_in_sigmas,
                nemitt_x=self.kwargs["nemitt_x"], nemitt_y=self.kwargs["nemitt_y"])

        elif item == "gaussian":
            zeta, delta = xp.generate_longitudinal_coordinates(
                line=self.line,
                num_particles=num_particles, distribution='gaussian',
                sigma_z=10e-2)  # , line=self.kwargs["line"])
            x_in_sigmas, px_in_sigmas = xp.generate_2D_gaussian(num_particles)
            y_in_sigmas, py_in_sigmas = xp.generate_2D_gaussian(num_particles)
            self.particle = self.line.build_particles(
                zeta=zeta, delta=delta,
                x_norm=x_in_sigmas, px_norm=px_in_sigmas,
                y_norm=y_in_sigmas, py_norm=py_in_sigmas,
                nemitt_x=self.kwargs["nemitt_x"], nemitt_y=self.kwargs["nemitt_y"])

        elif item == "matched_gaussian":
            self.particle = xp.generate_matched_gaussian_bunch(
                _context=self.context, num_particles=num_particles, total_intensity_particles=self.kwargs["bunch_intensity"],
                nemitt_x=self.kwargs["nemitt_x"], nemitt_y=self.kwargs["nemitt_y"], sigma_z=self.kwargs["sigma_z"],
                line=self.line, particle_ref=self.line.particle_ref)
            self.particle.circumference = self.line.get_length()
            # self.particle._init_random_number_generator()
            
        else:
            self.particle = self.line.build_particles(_context=self.context, x=self.kwargs['x'], y=self.kwargs['y'])


    def PyHT_particle(self):

        #PyHEADTAIL
        particles = gen.generate_Gaussian6DTwiss(
            macroparticlenumber= self.kwargs["num_particles"]
,
            intensity=self.kwargs["bunch_intensity"],
            charge=e,
            mass=m_e,
            circumference=self.kwargs["line"].get_length(),
            gamma=self.kwargs["gamma"],
            alpha_x=0.0,
            alpha_y=0.0,
            beta_x=self.twiss['betx'][-1],
            beta_y=self.twiss['bety'][-1],
            beta_z=self.kwargs['sigma_z'] / self.kwargs['sigma_e'],
            epsn_x=self.kwargs["nemitt_x"],
            epsn_y=self.kwargs["nemitt_y"],
            epsn_z=self.kwargs["nemitt_z"],
        )

        x0 = np.copy(particles.x)
        px0 = np.copy(particles.xp)
        y0 = np.copy(particles.y)
        py0 = np.copy(particles.yp)
        zeta0 = np.copy(particles.z)
        delta0 = np.copy(particles.dp)

        # XSuite
        particles = xp.Particles(
            _context=self.context,
            circumference=self.kwargs["line"].get_length(),
            particlenumber_per_mp=self.kwargs["bunch_intensity"] / self.kwargs["bunch_intensity"],
            q0=1,
            mass0=m_e,
            gamma0=self.kwargs["gamma"],
            x=np.zeros(2 * len(x0))
        )
        np2ctx = self.context.nparray_to_context_array
        particles.x[::2] = np2ctx(x0)
        particles.px[::2] = np2ctx(px0)
        particles.y[::2] = np2ctx(y0)
        particles.py[::2] = np2ctx(py0)
        particles.zeta[::2] = np2ctx(zeta0)
        particles.delta[::2] = np2ctx(delta0)
        particles.state[1::2] = 0
        self.particle = particles

    @property
    def xsuite_beam(self):
        return self._xsuite_beam
    @xsuite_beam.setter
    def xsuite_beam(self, item):
        self._xsuite_beam = item
        if item:
            self.xsuite_particle()

    @property
    def PyHT_beam(self):
        return self._PyHT_beam

    @PyHT_beam.setter
    def PyHT_beam(self, item):
        self._PyHT_beam = item
        if item:
            self.PyHT_particle()

    @property
    def based_on_ref_particle(self):
        return self._based_on_ref_particle

    @based_on_ref_particle.setter
    def based_on_ref_particle(self, item):
        self._based_on_ref_particle = item
        if item and self.kwargs["line"]:
            self.xsuite_based_on_reference_particle()




class BEAM_Parameters:
    """
    Calculating the beam parameters based on the mode of the operation
    """

    def __init__(self, mode: str = "inj90_sps", h_rf: float = None, *args, **kwargs):
        base_path = "../Input_data/Modes"
        if mode == "h":
            path_to_input = os.path.join(base_path, "_h_.json")
        elif mode == "inj60":
            path_to_input = os.path.join(base_path, "_inj60_.json")
        elif mode == "inj60_sps":
            path_to_input = os.path.join(base_path, "_inj60_sps.json")
        elif mode == "inj90":
            path_to_input = os.path.join(base_path, "_inj90_.json")
        elif mode == "inj90_sps":
            path_to_input = os.path.join(base_path, "_inj90_sps.json")
        elif mode == "z":
            path_to_input = os.path.join(base_path, "_z_.json")
        elif mode == "w":
            path_to_input = os.path.join(base_path, "_w_.json")
        elif mode == "tt":
            path_to_input = os.path.join(base_path, "_tt_.json")
        else:
            raise ValueError("The mode is either None or not found. Please check the mode and try again!")

        with open(path_to_input) as file:
            initial_data = json.load(file)
        for k, v in initial_data.items():
            if v is not None:
                setattr(self, k, v)

        self.beta_x_inj = self.length / (2 * pi * self.Q_x)
        self.beta_y_inj = self.length / (2 * pi * self.Q_y)
        self.freq = c / self.length * h_rf
        self.p0 = self.Etot * e / c

        self.E_loss =  self.Cgamma * (self.Etot*1e-9) ** 4 / (2 * pi) * self.I2 * 1e9   # Synchrotron energy loss per turn
        rho = e ** 5 * self.Etot ** 4 / (3 * epsilon_0 * m_e ** 4 * c ** 8 * self.E_loss)
        # self.I2 = 2.0 * pi / rho
        # self.I3 = 2.0 * pi / rho ** 2.0
        self.I4 = self.length * self.alpha / rho ** 2


        self.set_alpha()
        self.set_freq(self.freq)

        self.V_()
        self.dp_()
        self.sigE2_eq()
        self._V_RF = self._V_RF()
        self.synchrotron_inputs()

    @property
    def V_RF(self):
        return self._V_RF

    def __str__(self):
        return f"The mode of the Storage Ring is: {self.mode}"

    def set_freq(self, freq=None):
        if freq is not None:
            self.freq = freq
        else:
            self.freq = 800e6  # MHz default frequency

        self.lambdaRF = c/self.freq # RF wavelength
        self.frev = c/self.length
        self.h = self.freq/self.frev
        self.freq = 800e6 * (1 - self.eta * self.sigma_e)

    def sigE2_eq(self):
        T0 = self.length / c
        self.tx = 1/((2*self.Cgamma*(self.Etot*1e-9)**3*self.I2)/(4.*np.pi*T0))
        self.sig_e_eq = np.sqrt(self.Cq*self.gamma**2*self.I3/(2*self.I2 + self.I4))#*(self.Etot*1e-9)**2)
        self.emit_eq = self.Cq * self.gamma**2 * self.I5 / self.I2 # geometrical equilibrium emittance
        self.epsnx_eq = self.emit_eq * self.gamma # normalized equilibrium emittance X
        self.epsny_eq = self.epsnx_eq #* 2e-3 # normalized equilibrium emittance Y
        # self.emit_z = 4 * pi * (self.sigma_z / c) * self.sigma_e  # longitudinal emittance = 4*pi*sigma_e*sigma_t[eVs]
        # emit_s = 4 * np.pi * sigma_z * sigma_delta * p0 / constants.e  # eVs for PyHEADTAIL ???
        # self.Q_s = np.sqrt(e * voltage * eta * h / (2 * pi * betar * constants.c * p0))
        # sigma_delta = Q_s * sigma_z / (averageRadius * eta)

    def set_alpha(self, alpha=None):
        """
        based on 'Handbook of Accelerator Physics and Engineering' by Alex Chao
        :param alpha: momentum compaction
        :return: E_loss and Vtot
        """
        if alpha is not None:
            self.alpha = alpha
        self.gammat = 1 / np.sqrt(self.alpha)  # transition energy
        self.gamma = 1 + self.Etot / self.Erest
        self.eta = self.alpha - 1 / self.gamma ** 2  # momentum compaction
        self.beta = np.sqrt(1 - 1 / self.gamma ** 2)  # normalized velocity

    def V_(self, sigma_e=None, sigma_z=None, Vt=None)-> None:
        """
            <p_gamma> = c * C_gamma / (2 pi * Circum) E**4 I_2
            where E should be in GeV, C_gamma is constatnt = 4 pi / 3 * r_e / (m_e c**2) = 8.846e-5
            here self.Vtot will be created.
        :param sigma_e: energy spread
        :param sigma_z: bunch length
        :param Vt: bunch length in section "Equilibrium beam emittances
        """
        if sigma_z is not None:
            self.sigma_z = sigma_z
        if sigma_e is not None:
            self.sigma_e = sigma_e
        self.Vtot = np.sqrt(( self.lambdaRF * self.eta * self.sigma_e ** 2
                              * self.Etot * self.length / (self.sigma_z ** 2 * 2 * pi * self.beta ** 3)) ** 2 + (self.Egain + self.E_loss) ** 2)  # total voltage in V
        # self.Vtot = np.sqrt( (self.lambdaRF*self.eta*self.sigma_e**2*self.Etot*self.length/self.sigma_z**2/2/np.pi/self.beta**3)**2
        #                      + (self.Egain + self.E_loss)**2 ) # total voltage in V
        sig_e_2 = self.Cq *self.gamma ** 2 * self.I3 / (2 * self.I2 + self.I4)   #  = (sigma_e / E0)**2
        self.eq_sig_e = np.sqrt(sig_e_2) * self.Etot
        self.emit_z = 4 * pi * (self.sigma_z / c) * self.sigma_e
        # self.Vtot = (c/self.frev)**2 / (2*pi) * self.eta * self.Etot/ (self.h * self.sigma_z ** 2) * sig_e_2   # Etot in eV
        # self.Vtot = (c/self.freq)**2 / (2*pi) * self.eta * self.Etot/ (self.h * self.sigma_z ** 2) * sig_e_2   # Etot in eV


    def dp_(self, Vx=None):
        if Vx is None:
            Vx = self.Vtot
        U0 = self.Cgamma * (self.Etot * 1e-9) ** 4 / 2 / np.pi * self.I2 * 1e9  # Synchrotron energy loss per turn
        phis = np.arcsin((self.Egain + U0) / Vx)  # phase synchrone
        self.gradient = Vx / self.length  # accelerating gradient
        if self.gamma > self.gammat:
            phis = pi - phis
        else:
            phis = self.phis
            self.Egain = self.Vtot * phis - U0
        fac = 2 * self.beta ** 3 * self.Etot * self.lambdaRF / (pi * self.eta)
        self.dEmax = np.sqrt(abs(np.cos(phis) - (pi / 2 - phis) * np.sin(phis)) * fac * self.gradient)
        self.dp = self.dEmax / self.Etot
        self.Qs = self.length / pi * np.sqrt(np.abs(self.gradient / fac * np.cos(phis)))  # synchrotron tune

    def dp_vrf(self, x):
        """
        All equations are obtained from "DesignofElectronStorageandDampingRings Part9:SynchrotronLightSources,
        Andy Wolski, USPAS, 2013"
        :param x: V_rf as input to calculate the minimum Vrf possible
        :return: V_rf
        """
        dpt = self.dpt
        E0 = self.Etot
        alpha_c = self.alpha
        ##### adnan
        # self.phis = pi/2 - np.arccos(U0/x)
        # self.Qs = np.sqrt(x/E0 * (np.cos(self.phis) * alpha_c * self.h) / (2*pi))
        #####
        phis = pi - np.arcsin(self.E_loss/x)
        nu_s = np.sqrt(-x/E0 * (np.cos(phis) * alpha_c * self.h) / (2*pi))   # synchrotron tune
        delta_rf_max = (2 * nu_s / (self.h * alpha_c)) * np.sqrt((1+ (phis - pi/2)*np.tan(phis)))
        return delta_rf_max - dpt

    def _V_RF(self):
        from scipy import optimize
        # V_rf = fsolve(self.bunch_V_rf, self.Vtot)[0]
        # V_rf = fsolve(self.dp_vrf, self.Vtot)[0]
        V_rf = np.float64(optimize.newton_krylov(self.dp_vrf, self.Vtot))
        self.lag = 180 # (pi - np.arcsin(self.E_loss / V_rf)) * 180 /pi # 179.75 #
        # self.lag = 179.78 #

        return V_rf

    def bunch_V_rf(self, v):
        """
        From Alex Chao, "Handbook of Accelerator..." section Equilibrium beam emittance
        :param v: voltage of the cavity
        :return: 0
        """
        sig_e = np.sqrt(self.Cq * self.I3 / (2*self.I2)) * self.gamma
        U0 = self.Cgamma * (self.Etot * 1e-9) ** 4 / (2 * pi) * self.I2 * 1e9
        phis = pi - np.arcsin(U0/v)
        h = self.freq / self.frev
        res = np.sqrt(2 * pi) * c / (2 * pi * self.frev) * \
            np.sqrt((-1 * self.eta * self.Etot / (h * v * np.cos(phis)))) * sig_e
        return self.sigma_z - res

    def synchrotron_inputs(self):
        ## SYNCHROTRON RADIATION LONGITUDINAL
        self.damping_time_z_turns = 2 * self.Etot * self.I2 / ((2 * self.I2 + self.I4) * self.E_loss)

        ## SYNCHROTRON RADIATION TRANSVERSE
        self.damping_time_x_turns = 2 * self.Etot * self.I2 / ((self.I2 - self.I4) * self.E_loss)
        self.damping_time_y_turns = 2 * self.Etot * self.I2 / (self.I2 * self.E_loss)
    
    

