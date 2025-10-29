import json
import os
import random
import string

import numpy as np
import scipy.constants as cons
import xtrack as xt
from cpymad.madx import Madx


class beam_param2:
    def __init__(self, mode, **kw):
        if mode is None:
            print("No mode entered -> default = z")
            mode = "z"
        self.filename()
        self.read_param(mode)
        self.set_param()

    def filename(self):
        parent_dir = os.getcwd()
        print(parent_dir)
        input_dir = parent_dir + "/input_data"
        self.filename = input_dir + "/Booster_parameter_table.json"

    def read_param(self, mode):
        inputs_tab = json.load(open(self.filename))
        # define variables
        self.C = inputs_tab["C"]["value"]  # circumference [m]
        self.Np = inputs_tab["Np"][mode]  # number of particles per bunch
        self.Nb = inputs_tab["Nb"][mode]  # number of bunches
        self.Etot = inputs_tab["E"]["injection"]  # energy at injection [eV]
        self.epsnx = inputs_tab["bunch"]["epsnx"]["value"]  # normalised horizontal emittance [m]
        self.epsny = inputs_tab["bunch"]["epsny"]["value"]  # normalised horizontal emittance [m]
        self.sigmaz = inputs_tab["bunch"]["sigmaz"]["value"]  # bunch length at injection [m]
        self.sigmae = inputs_tab["bunch"]["sigmae"]["value"]  # energy spread at injection
        self.Qx = inputs_tab["optics"]["Qx"][mode]  # horizontal tune
        self.Qy = inputs_tab["optics"]["Qy"][mode]  # vertical tune
        self.chix = inputs_tab["optics"]["chix"][mode]  # horizontal chromaticity
        self.chiy = inputs_tab["optics"]["chiy"][mode]  # horizontal chromaticity
        self.alpha = inputs_tab["optics"]["alpha"][mode]  # momentum compaction
        self.I2 = inputs_tab["optics"]["I2"][mode]  # 2nd synchrotron integral
        self.I3 = inputs_tab["optics"]["I3"][mode]  # 3rd synchrotron integral
        self.I5 = inputs_tab["optics"]["I5"][mode]  # 5th synchrotron integral
        self.I6 = 0  # 6th synchrotron integral
        self.dpt = inputs_tab["optics"]["dpt"][mode]  # maximum energy acceptance at injection
        self.damp_xy = inputs_tab["optics"]["damp_xy"][mode]  # transverse damping time at injection energy
        self.damp_s = inputs_tab["optics"]["damp_s"][mode]  # longitudinal damping time at injection energy
        self.coupling = inputs_tab["optics"]["coupling"][mode]  # horizontal vertical coupling
        self.Cq = 3.8319e-13
        self.Cgamma = 8.846e-05
        self.Erest = 510998.9499961642  # rest energy [eV]
        self.Egain = 0  # energy gain [eV]
        self.freq = inputs_tab["RF"]["RF_freq"][mode]  # RF frequency [Hz]
        self.Vtot = inputs_tab["RF"]["Vtot"][mode]  # total cavities voltage [eV]
        self.Qs = inputs_tab["RF"]["Qs_inj"][mode]  # synchronous tune at injection
        self.phi_s = inputs_tab["RF"]["phis_inj"][mode]  # synchronous phase at injection

    def set_param(self):
        self.lambdaRF = cons.c / self.freq  # RF wavelength
        self.frev = cons.c / self.C  # revolution frequency
        self.h = self.freq / self.frev  # Schottky number
        self.U0 = (
            self.Cgamma * (self.Etot * 1e-9) ** 4 / 2 / np.pi * self.I2 * 1e9
        )  # Synchrotron energy loss per turn
        self.gamma = self.Etot / self.Erest
        self.sig_e_eq = np.sqrt(self.Cq * self.gamma**2 * self.I3 / (2 * self.I2))  # *(self.Etot*1e-9)**2)
        self.emit_eq = self.Cq * self.gamma**2 * self.I5 / self.I2  # geometrical equilibrium emittance
        self.epsnx_eq = self.emit_eq * self.gamma  # normalized equilibrium emittance X
        self.epsny_eq = self.epsnx_eq * 2e-3  # normalized equilibrium emittance Y
        self.eta = 1 / self.gamma**2 - self.alpha  # momentum compaction


def make_unique(filename):
    make_unique = (
        lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
    )
    return make_unique


def madx_import(filename, export):
    """Function that imports madx optics and converts it
    base_name : file base name ex. FCC_heb
    mode : H, W, tt, Z
    seq_name : sequence name
    path : madx files path
    """
    filename = path2 + hfd
    mad = Madx()
    mad.verbose(switch=False)
    mad.call(filename)
    mad.beam()
    seq_name = "fcc_heb"
    mad.use(seq_name)
    line = xt.Line.from_madx_sequence(
        sequence=mad.sequence[seq_name],
        deferred_expressions=True,
        install_apertures=True,
        apply_madx_errors=False,
    )
    if export is True:
        line.to_json(filename.replace("seq", "json"))
    return line


def _det_beam_matrix(sigma11, sigma12, sigma22):
    """Function which computes the determinant of the 2x2 beam matrix as defined
    in F.Loehl 2005
    Args:
        sigma11: cov(u,u)- disp(u)**2*cov(dp,dp)
        sigma12: cov(u,up) - disp(u)*disp(up)*cov(dp,dp)
    """
    return sigma11 * sigma22 - sigma12 * sigma12


def emittance(u, up, dp):
    """Cython function to calculate the effective (neglecting dispersion)
    emittance of datasets u and up, i.e. a coordinate-momentum pair.
    To calculate the emittance, one needs the mean values of quantities u and
    up.
    Args:
        u spatial coordinate array
        up momentum coordinate array
        dp momentum deviation array: (p-p_0)/p_0. If None, the effective
           emittance is computed instead (dispersion is set to 0)
    """
    covariance = cov
    sigma11 = 0.0
    sigma12 = 0.0
    sigma22 = 0.0
    cov_u2 = covariance(u, u)
    cov_up2 = covariance(up, up)
    cov_u_up = covariance(up, u)

    term_u2_dp = 0.0
    term_u_up_dp = 0.0
    term_up2_dp = 0.0

    if dp is not None:  # if not None, assign values to variables involving dp
        cov_dp2 = covariance(dp, dp)

        if cov_dp2 != 0:
            cov_u_dp = covariance(u, dp)
            cov_up_dp = covariance(up, dp)

            term_u2_dp = cov_u_dp * cov_u_dp / cov_dp2
            term_u_up_dp = cov_u_dp * cov_up_dp / cov_dp2
            term_up2_dp = cov_up_dp * cov_up_dp / cov_dp2

    sigma11 = cov_u2 - term_u2_dp
    sigma12 = cov_u_up - term_u_up_dp
    sigma22 = cov_up2 - term_up2_dp

    return np.sqrt(_det_beam_matrix(sigma11, sigma12, sigma22))


def cov(a, b):
    r"""function which calculates the covariance
    (not the covariance matrix!) of two data sets
    a and b using a shifted single pass algorithm
    definition: cov(a,b) = E[(A - E[A])*(B - E[B])]
    implementation: cov(a,b) = 1/(n-1) \sum_{i=1}^n (a_i -<a>)*(b_i -<b>)
    a and b do not necessarily have to reference different data -> var
    shifts are for makeing the algorithm more stable against cancellation
    Args:
        a: numpy array, a.shape[0] defines n. n must be > 1
        b: numpy array, at least with length a.shape[0]

    ~ 3 times faster than cov() for n > 1e5 (timed using %timeit)
    Faster than np.cov() because it does not compute the whole cov matrix
    """
    n = a.shape[0]
    if n < 2:
        return 0.0
    shift_a = a[0]
    shift_b = b[0]
    a_sum = 0.0
    b_sum = 0.0
    ab_sum = 0.0
    for i in np.arange(n):
        a_sum += a[i] - shift_a
        b_sum += b[i] - shift_b
        ab_sum += (a[i] - shift_a) * (b[i] - shift_b)
    return (ab_sum - a_sum * b_sum / n) / (n - 1)
