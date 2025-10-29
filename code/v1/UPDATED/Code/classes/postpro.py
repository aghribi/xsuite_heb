from .Global_imports import os, sys, plt, np, sp, xp

class Postprocessing():
    def __init__(self):
        pass
    
    @classmethod
    def RMS(self, bunch:xp.Particles):
        """Calculating root mean square of 6D phase space

        Args:
            bunch (xp.Particles): x particle bunch under tracking. Should be in ContectCpu.

        Returns:
            RMS values: sigma_ : z, dp or (delta_e), x, y, xp, yp
        """
        sigma_z  = np.std(bunch.zeta)
        sigma_e  = np.std(bunch.delta)
        sigma_x  = np.std(bunch.x)
        sigma_y  = np.std(bunch.y)
        sigma_xp = np.std(bunch.xp)
        sigma_yp = np.std(bunch.yp)
        
        # sigma_z = np.sqrt(np.mean(np.square(bunch.zeta - np.mean(bunch.zeta))))
        # sigma_e = np.sqrt(np.mean(np.square(bunch.delta - np.mean(bunch.delta))))
        # sigma_x = np.sqrt(np.mean(np.square(bunch.x - np.mean(bunch.x))))
        # sigma_y = np.sqrt(np.mean(np.square(bunch.y - np.mean(bunch.y))))
        # sigma_xp = np.sqrt(np.mean(np.square(bunch.xp - np.mean(bunch.xp))))
        # sigma_yp = np.sqrt(np.mean(np.square(bunch.yp - np.mean(bunch.yp))))
        
        return sigma_z, sigma_e, sigma_x, sigma_y, sigma_xp, sigma_yp
    
    
    @classmethod
    def Average(self, bunch:xp.Particles, turn:int, 
                mean_z:np.array, mean_dp:np.array, 
                mean_x:np.array, mean_y:np.array, 
                mean_xp:np.array, mean_yp:np.array)->None:
        """Calculating average value of 6D phase space

        Args:
            bunch (xp.Particles): x particle bunch under tracking. Should be in ContectCpu.

        Returns:
            RMS values: sigma_ : x,y,z, xp, yp, dp or (delta_e)
        """
        mean_z[turn]  = np.mean(bunch.zeta)
        mean_dp[turn] = np.mean(bunch.delta)
        mean_x[turn]  = np.mean(bunch.x)
        mean_y[turn]  = np.mean(bunch.y)
        mean_xp[turn] = np.mean(bunch.xp)
        mean_yp[turn] = np.mean(bunch.yp)
    
    
    @classmethod
    def emittance(self, bunch:xp.Particles, alpha_x:float, alpha_y:float, beta_x:float, beta_y:float)->tuple[float]:
        """calculating emittance, based on Twiss parameters and bunch phase space
           2 * J_x = gamma_x * x^2 + 2 alpha_x x * p_x + beta_x px^2.
           eps_x = <J_x>     
        Args:
            bunch: trached bunch
            alpha_x: Twiss :=> alpha x
            alpha_y: Twiss :=> alpha y
            beta_x : Twiss :=> beta x
            beta_y : Twiss :=> beta_y

        Returns:
            _type_: _description_
        """
        gamma_x = (1.0 + alpha_x**2) / beta_x
        gamma_y = (1.0 + alpha_y**2) / beta_y
        
        eps_x = 0.5 * (gamma_x * np.mean(np.square(bunch.x)) + 
                       2 * alpha_x * np.mean(bunch.x * bunch.px) + 
                       beta_x * np.mean(np.square(bunch.px)))
        
        eps_y = 0.5 * (gamma_y * np.mean(np.square(bunch.y)) + 
                       2 * alpha_y * np.mean(bunch.y * bunch.py) + 
                       beta_y * np.mean(np.square(bunch.py)))
        return (eps_x, eps_y)


    @classmethod
    def plot_turn(cls, 
                  turn_number:int,
                  fig_path:str,
                  bunch_intensity:float,
                  sigma_z:list[float], 
                  sigma_e:list[float], 
                  sigma_x:list[float], 
                  sigma_y:list[float], 
                  sigma_xp:list[float], 
                  sigma_yp:list[float])-> None:
        """This function every {turn number} plots sigma_x, sigma_y, sigma_z, and delta_e and save it
            in fig_path/bunch_intensity 

        Args:
            turn_number (int): the current turn number to save
            fig_path (string): the path you want to save 
            bunch_intensity (float): current bunch intensity
            sigma_z  (list): Output of RMS function for sigma_z
            sigma_e  (list): Output of RMS function for delta_e
            sigma_x  (list): Output of RMS function for sigma_x
            sigma_y  (list): Output of RMS function for sigma_y
            sigma_xp (list): Output of RMS function for sigma_xp
            sigma_yp (list): Output of RMS function for sigma_yp
        """
        plt.close('all')
        fig, ax = plt.subplots(3,2, figsize=(20, 25))
        fig.suptitle(f"Turn number: {turn_number+1}")

        ax[0,0].plot(sigma_z[:turn_number] * 1000)
        ax[0,0].set_title("$\sigma_z$")
        ax[0,0].set_ylabel("$\sigma_z$ [mm]")
        ax[0,0].set_xlabel("turns")

        ax[0,1].plot(sigma_e[:turn_number])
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
        
        ax[2,0].plot(sigma_xp[:turn_number])
        ax[2,0].set_title("$\sigma_{xp}$")
        ax[2,0].set_ylabel("$\sigma_{xp}$")
        ax[2,0].set_xlabel("turns")
        
        ax[2,1].plot(sigma_yp[:turn_number])
        ax[2,1].set_title("$\sigma_{yp}$")
        ax[2,1].set_ylabel("$\sigma_{yp}$")
        ax[2,1].set_xlabel("turns")
        if not os.path.exists(fig_path):
            os.mkdir(fig_path)
        plt.savefig(os.path.join(fig_path, "img.png"))
    

    @classmethod
    def compute_moment(cls, bunch, n_turn, max_mom_order, mom_x, mom_y, mom_z, mean_x, mean_y, mean_z):
        mom_x[0,n_turn] = mean_x[n_turn]
        mom_y[0,n_turn] = mean_y[n_turn]
        mom_z[0,n_turn] = mean_z[n_turn]
        
        z_centred = bunch.z-mean_z[n_turn]
        z_centred_powered = z_centred
        
        for ii in range(1, max_mom_order+1):
            mom_x[ii, n_turn] = np.mean(bunch.x*z_centred_powered)
            mom_y[ii, n_turn] = np.mean(bunch.y*z_centred_powered)
            mom_z[ii, n_turn] = np.mean(z_centred_powered)
            z_centred_powered *= z_centred