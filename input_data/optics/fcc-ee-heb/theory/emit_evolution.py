# -*- coding: utf-8 -*-
"""
Created on Mon Nov  8 13:02:31 2021

@author: Achance
"""

# -*- coding: utf-8 -*-
"""
Created on Thu Oct  7 14:11:56 2021

@author: bdalena
"""

from scipy.integrate import solve_ivp
import scipy.constants as cons
import numpy as np
import matplotlib.pyplot as plt

from matplotlib import rc
rc("figure", dpi=200)
rc("legend", columnspacing=1.2, handletextpad=0.4, 
   handlelength=2, labelspacing=0.4, borderaxespad=0.4)

import sys
sys.path.append("..")

from tfs_file import TfsFile
from IBS2 import IBS

# physical constant
Cq = 3.8319e-13        # [m]
Cg = 8.846e-5         # [m/GeV^3]
clight = cons.c   # [m/s]
mec2 = cons.m_e*cons.c**2/cons.e*1e-9  # [GeV] mass of electron in GeV

class EmitEvolution:
    __default_values__ = {
        "En": 20,
        "I2": 0.00060408,
        "I3": 5.28807597325e-08,
        "I5": 5.20438e-11,
        "ex": 1e-6,
        "ey": 1e-6,
        "sige": 1e-3,
        "sigt": 1e-3,
        "alfa": 7.3601882786e-06,
        "voltage": 20,
        "coupling": 1e-4,
        "tmin": 0., "tmax": 1.,
        "length": 91172.69,
        "mass": mec2
        }
    def __init__(self, tfs_file=None, with_IBS=False, **kw):
        self.with_IBS=with_IBS
        kw_def = dict(EmitEvolution.__default_values__)
        for key, val in kw_def.items():
            setattr(self, key, val)
        self.tfs_file = None
        self.calc_IBS = None
        if tfs_file is not None: 
            self.load_file(tfs_file)
            if self.with_IBS: self.calc_IBS = IBS(self.tfs_file, verbose=False)
        for key, val in kw.items():
            setattr(self, key, val)
        self.T0 = self.length/cons.c
        if callable(self.En):
            self.sigE2 = (self.sige*self.En(0))**2
        else:
            self.sigE2 = (self.sige*self.En)**2

    def load_file(self, tfs_file):
        if isinstance(tfs_file, TfsFile):
            self.tfs_file = tfs_file
        else:
            self.tfs_file = TfsFile(tfs_file)
        for i in [1,2,3,4,5,6,8]:
            setattr(self, f"I{i:d}", self.tfs_file.params[f"synch_{i:d}"])
        self.En = self.tfs_file.params['energy']
        self.ex = self.tfs_file.params['ex']
        self.ey = self.tfs_file.params['ey']
        self.sige = self.tfs_file.params['sige']
        self.sigt = self.tfs_file.params['sigt']
        self.alfa = self.tfs_file.params['alfa']
        self.length = self.tfs_file.params['length']
        self.mass = self.tfs_file.params['mass']
        
    def emit_eq(self, En=None, I2=None, I3=None , I5=None):
        if En is None: En = self.En
        if I2 is None: I2 = self.I2
        if I3 is None: I3 = self.I3
        if I5 is None: I5 = self.I5
        tx = 1/((Cg*En**3*I2)/(4.*np.pi*self.T0))
        tl = tx/2.
        gamma = En/self.mass
        ex0 = Cq*gamma**2*I5/I2
        dE02 = Cq*gamma**2*I3/(2*I2)*En**2
        self.tx = tx
        self.ty = tx
        self.tl = tl
        self.ex_eq = ex0
        self.ey_eq = ex0*self.coupling
        self.sigE2_eq = dE02
        return (tx, tl, ex0, dE02)
    
    def emievol(self, s, vals):
        # Lattice parameters and Radiation Integrals
        # system of differential equations to study the evolution of emittances 
        #  de_x/dt= - e_x Cg En^3 I_2/2pi/T0 + Cq Cg En^5 I_5/ 2pi/ T0/ (mc^2)^2
        #  de_y/dt= - e_y Cg En^3 I_2/2pi/T0
        #  dE/dt  = + K  # constant gain in energy can be changed
        if callable(self.En):
            En = self.En(s)
        else:
            En = self.En
        if callable(self.I2):
            I2 = self.I2(s)
        else:
            I2 = self.I2
        if callable(self.I3):
            I3 = self.I3(s)
        else:
            I3 = self.I3
        if callable(self.I5):
            I5 = self.I5(s)
        else:
            I5 = self.I5            
        self.emit_eq(En=En, I2=I2, I3=I3, I5=I5)
        if self.with_IBS:
            sigE = np.sqrt(vals[2])/En
            self.calc_IBS.update(energy=En, ex=vals[0], ey=vals[1], 
                                 sige=sigE, sigt=self.sigt)
            facx = 1.-self.calc_IBS.tauxm1*self.tx
            facl = 1.-self.calc_IBS.taulm1*self.tl
            facy = 1.-self.calc_IBS.tauym1*self.ty
        else:
            facx, facl, facy = 1., 1., 1.
        fun = [
            -2*(facx*vals[0]-self.ex_eq)/self.tx,
            -2*(facy*vals[1]-self.ey_eq)/self.ty,
            -2*(facl*vals[2]-self.sigE2_eq)/self.tl
            ]
        #f[2] = 1.
        return np.array(fun)
    
    def run(self, t_eval=None, kick=False, **kw):
        for key in ["En", "I2", "I3", "I5", "ex", "ey", "sige", "tmax"]:
            if key in kw.keys():
                setattr(self, key, kw[key])        
        if callable(self.En):
            E0 = self.En(0)
            En = self.En
        else:
            E0 = self.En
            En = lambda x: self.En
        y0 = [self.ex, self.ey, (self.sige*E0)**2]
        if not kick:
            self.res = solve_ivp(
                self.emievol, t_span=(0, self.tmax), y0=y0, 
                t_eval = t_eval, method='RK45', atol=1e-15, rtol=1e-6)
        else:
            self.res = Container()
            self.res.t = t_eval
            tab_dt = self.res.t[1:]-self.res.t[:-1]
            y0 = np.array(y0)
            y1 = np.array(y0)
            self.res.y = [y0]
            for t, delta in zip(self.res.t[:-1], tab_dt):
                y1 = y0 + self.emievol(t, y0)*delta
                self.res.y.append(y1)
                y0 = y1
            self.res.y = np.array(self.res.y).T
            print(self.res.y.shape)
        self.res.y[0] *= 1e9
        self.res.y[1] *= 1e9
        self.res.y[2] = np.sqrt(self.res.y[2])/En(self.res.t)*1e3
        return self.res

class Container:
    pass

if __name__ == "__main__":
    dEdt = 80
    Einj = 20
    mode = "Z"
    tar_emitx = {"Z":0.71e-9, "W": 2.16e-9, "H": 0.64e-9, "ttbar": 1.49e-9}
    tar_emity = {"Z":1.42e-12, "W": 4.32e-12, "H": 1.29e-12, "ttbar": 2.98e-12}
    tar_sigE = {"Z":3.9e-4, "W": 6.9e-4, "H": 1.03e-3, "ttbar": 1.57e-3}
    tar_sigE_BS = {"Z":1.3e-3, "W": 1.54e-3, "H": 1.85e-3, "ttbar": 2.29e-3}
    tar_Eext = {"Z":45.6, "W": 80, "H": 120, "ttbar": 182.5}
    coupling = 2e-3

    file_in = "../optics_Oide_PA31/FCCee_heb_ref_modeZ.tfs"

    Eext = tar_Eext[mode]
    emitx_ref = tar_emitx[mode]
    emity_ref = tar_emity[mode]
    sigE0_ref = tar_sigE[mode]
    injtime = 0.2
    acctime = (Eext-Einj)/dEdt
    exttime = 0.2
    injtime = 24.
    acctime = 1.2
    exttime = 0.
    tmax = injtime + acctime + exttime
    tval = np.linspace(0., tmax, 101)   
    nn = 8
    I2 = 0.00060408
    I3 = 5.28807597325e-08
    I5 = 5.20438e-11
    ex0, ey0 = 4e-9,0.4e-9
    ex0min = 10e-6*mec2/Einj
    ex0max = 50e-6*mec2/Einj
    step_ex0 = 40e-6*mec2/Einj
    sigE0min = 5e-4
    sigE0max = 5e-3
    step_sigE0 = 2.5e-4
    
    dir_out = "C:/01_Projets/02_EnCours/Collisionneurs/FCC/ee/02_Presentations/2021_11_22_booster_injection/Images/"
    save_plt = False
    ext = "png"
    
    arr_ex0 = np.arange(ex0min, ex0max+0.5*step_ex0, step_ex0)
    arr_sigE0 = np.arange(sigE0min, sigE0max, step_sigE0)#*Einj
    arr_ex0 = np.linspace(ex0min, ex0max, 2)
    arr_sigE0 = np.linspace(sigE0min, sigE0max, 2)#*Einj
    def rampE(t):
        test1 = (t > injtime)
        test2 = (t < injtime + acctime)
        Eend = (Eext-Einj)*((t-injtime)/acctime-1)
        return Einj + test1*((Eext-Einj) + test2*Eend)

    def rampI2(t, n):
        test1 = (t > injtime)
        test2 = (t < injtime + acctime)
        Eend = (1-n)*((np.abs(t-injtime)/acctime)**2-1)
        return I2*(n + test1*((1-n) + test2*Eend))

    def rampI5(t, n):
        test1 = (t > injtime)
        test2 = (t < injtime + acctime)
        Eend = (1-n)*((np.abs(t-injtime)/acctime)**2-1)
        return I5*(n + test1*((1-n) + test2*Eend))
          
    myEmit = EmitEvolution(file_in, coupling=coupling, with_IBS=False,
                           ex=4e-9, ey=0.4e-9, sige=1e-3,
                           En=rampE, I2=lambda x: 1*I2, 
                           I5=lambda x: 1*I5, tmax=tmax)
    # myEmit.run(t_eval=np.linspace(0,tmax,101))

    result_1 = np.array([
        myEmit.run(t_eval=np.linspace(0,tmax,101), ex=ex0, ey=ey0, sige=sigE0,
                   I2=lambda x: I2, I5=lambda x: I5).y
            for ex0, ey0, sigE0 in zip(arr_ex0, arr_ex0, arr_sigE0)
        ])

    plt.semilogy(myEmit.res.t, result_1[:,0].T)
    plt.xlim(0, tmax)
    ymax = np.max([1.1*ex0max, 1.1*emitx_ref])*1e9
    plt.ylim(0.1*ex0min*1e9, ymax)    
    plt.show()
    plt.semilogy(myEmit.res.t, result_1[:,1].T)
    plt.xlim(0, tmax)
    ymax = np.max([1.1*ex0max, 1.1*emitx_ref])*1e9
    plt.ylim(0.1*ex0min*1e9*coupling, ymax)
    plt.show()
    plt.plot(myEmit.res.t, result_1[:,2].T)
    plt.xlim(0, tmax)
    ymax = np.max([sigE0max, 1.1*sigE0_ref])*1e3
    plt.ylim(0, ymax)
    plt.show()

    myEmit = EmitEvolution(file_in, coupling=coupling, with_IBS=True,
                           ex=4e-9, ey=0.4e-9, sige=1e-3,
                           En=rampE, I2=lambda x: 1*I2, 
                           I5=lambda x: 1*I5, tmax=tmax)
    result_5 = np.array([
        myEmit.run(t_eval=np.linspace(0,tmax,101), ex=ex0, ey=ey0, sige=sigE0,
                   I2=lambda x: 1*I2, I5=lambda x: 1*I5,
                   kick=True).y
            for ex0, ey0, sigE0 in zip(arr_ex0, arr_ex0, arr_sigE0)
        ])
    
    plt.semilogy(myEmit.res.t, result_5[:,0].T)
    plt.xlim(0, tmax)
    ymax = np.max([1.1*ex0max, 1.1*emitx_ref])*1e9
    plt.ylim(0.1*ex0min*1e9, ymax)    
    plt.show()
    plt.show()
    plt.semilogy(myEmit.res.t, result_5[:,1].T)
    plt.xlim(0, tmax)
    ymax = np.max([1.1*ex0max, 1.1*emitx_ref])*1e9
    plt.ylim(0.1*ex0min*1e9*coupling, ymax)
    plt.show()
    plt.plot(myEmit.res.t, result_5[:,2].T)
    plt.xlim(0, tmax)
    ymax = np.max([sigE0max, 1.1*sigE0_ref])*1e3
    plt.ylim(0, ymax)
    plt.show()




    # tE, sigE0_ref = sigE2_eq(En=Eext, I2=I2, I3=I3)
    # sigE0_ref = np.sqrt(sigE0_ref)/Eext
    
    # plt.plot(tval, rampE(tval), "b-")
    # plt.axvline(injtime, linestyle="--", color="black")
    # plt.axvline(injtime+acctime, linestyle="--", color="black")
    # plt.xlabel(r"$t$ [s]")
    # plt.ylabel(r"$E_{beam}$ [GeV]")
    # plt.xlim(0, tmax)
    # plt.ylim(0, 1.1*Eext)
    # plt.text(injtime/2, 1.05*Eext, "flat injection", horizontalalignment='center')
    # plt.text(injtime+acctime/2, 1.05*Eext, "ramp", horizontalalignment='center')
    # plt.text(tmax-exttime/2, 1.05*Eext, "flat extraction", horizontalalignment='center')
    # if save_plt: plt.savefig(dir_out + f"energy_ramp_{mode}."+ext)
    # plt.show()

    # # plt.plot(tval, rampI2(tval, 8), "b-")
    # # plt.axvline(injtime, linestyle="--", color="black")
    # # plt.axvline(injtime+acctime, linestyle="--", color="black")
    # # plt.xlabel(r"$t$ [s]")
    # # plt.ylabel(r"$I2$ [GeV]")
    # # plt.xlim(0, tmax)
    # # plt.ylim(0, 9*I2)
    # # plt.show()
    
    # for nI2, nI5, nI3 in zip([1, nn], [1, nn], [1, nn]):   
    #     res = solve_ivp(emievol, t_span=(0, tmax), y0=arr_ex0, 
    #                     t_eval = tval, method='RK45', atol=1e-15,rtol=1e-6,
    #                     args=(rampE, lambda x: I2* nI2, lambda x: I5*nI5))#, vectorized=True)   
    #     resy = solve_ivp(emievol, t_span=(0, tmax), y0=arr_ex0, 
    #                      t_eval = tval, method='RK45', atol=1e-15,rtol=1e-6,
    #                      args=(rampE, lambda x: I2* nI2, lambda x: I5*nI5, coupling))#, vectorized=True)   
    #     resE = solve_ivp(sigEevol, t_span=(0, tmax), y0=arr_sigE0**2, 
    #                      t_eval = tval, method='RK45', atol=1e-12,rtol=1e-6,
    #                      args=(rampE, nI2*I2, nI3*I3))#, vectorized=True)   
    #     # print(res.t, res.y-emitx0)
    #     plt.semilogy(res.t, res.y.T*1e9)
    #     plt.axvline(injtime, linestyle="--", color="black")
    #     plt.axvline(injtime+acctime, linestyle="--", color="black")
    #     plt.axhline(emitx_ref*1e9, color='red', linestyle="--")#plot(res.t, y2)
    #     # plt.axhline(tar_Oide*1e9, color='red', linestyle="--")#plot(res.t, y2)
    #     plt.xlabel(r"$t$ [s]")
    #     plt.ylabel(r"$\epsilon_x$ [nm]")
    #     plt.xlim(0, tmax)
    #     ymax = np.max([1.1*ex0max, 1.1*emitx_ref])*1e9
    #     plt.ylim(0.1*ex0min*1e9, ymax)
    #     plt.text(injtime/2, ymax**0.9, "flat injection", horizontalalignment='center')
    #     plt.text(injtime+acctime/2, ymax**0.9, "ramp", horizontalalignment='center')
    #     plt.text(tmax-exttime/2, ymax**0.9, "flat extraction", horizontalalignment='center')
    #     if save_plt: plt.savefig(dir_out + f"emittance_I2x{nI2}_I5x{nI5}_{mode}."+ext)
    #     plt.show()

    #     plt.semilogy(resy.t, resy.y.T*1e9)
    #     plt.axvline(injtime, linestyle="--", color="black")
    #     plt.axvline(injtime+acctime, linestyle="--", color="black")
    #     plt.axhline(emity_ref*1e9, color='red', linestyle="--")#plot(res.t, y2)
    #     # plt.axhline(tar_Oide*1e9*coupling, color='red', linestyle="--")#plot(res.t, y2)
    #     plt.xlabel(r"$t$ [s]")
    #     plt.ylabel(r"$\epsilon_y$ [nm]")
    #     plt.xlim(0, tmax)
    #     ymax = np.max([1.1*ex0max, 1.1*emitx_ref])*1e9
    #     plt.ylim(0.1*ex0min*1e9*coupling, ymax)
    #     plt.text(injtime/2, ymax**0.9, "flat injection", horizontalalignment='center')
    #     plt.text(injtime+acctime/2, ymax**0.9, "ramp", horizontalalignment='center')
    #     plt.text(tmax-exttime/2, ymax**0.9, "flat extraction", horizontalalignment='center')
    #     if save_plt: plt.savefig(dir_out + f"emittancey_I2x{nI2}_I5x{nI5}_{mode}."+ext)
    #     plt.show()

    #     plt.plot(resE.t, np.sqrt(resE.y.T)/rampE(resE.t[:, np.newaxis])*1e3)
    #     plt.axvline(injtime, linestyle="--", color="black")
    #     plt.axvline(injtime+acctime, linestyle="--", color="black")
    #     plt.axhline(sigE0_ref*1e3, color='red', linestyle="--")#plot(res.t, y2)
    #     plt.xlabel(r"$t$ [s]")
    #     plt.ylabel(r"$\delta E/E [10^{-3}]$")
    #     plt.xlim(0, tmax)
    #     ymax = np.max([sigE0max, 1.1*sigE0_ref])*1e3
    #     plt.ylim(0, ymax)
    #     plt.text(injtime/2, 0.95*ymax, "flat injection", horizontalalignment='center')
    #     plt.text(injtime+acctime/2, 0.95*ymax, "ramp", horizontalalignment='center')
    #     plt.text(tmax-exttime/2, 0.95*ymax, "flat extraction", horizontalalignment='center')        
    #     if save_plt: plt.savefig(dir_out + f"energyspread_I2x{nI2}_I3x{nI3}_{mode}."+ext)
    #     plt.show()
    

