# -*- coding: utf-8 -*-
"""
Created on Wed Feb  2 15:42:17 2022

@author: Achance
"""

# ! **************************************************************************
# ! Note by F. Antoniou and F. Zimmermann March 2012
# ! Note that in this version the dispersion is corrected (multiplied by beta) 
# ! within the module as in the twiss table the disperion is given in the pt
# ! frame (dx/dpt) while for the ibs calculations the dx/dp is needed.
# !
# ! 12/02/2019 A. Saa Hernandez. Formulas for coasting beam corrected
# ! ***************************************************************************

import sys
import numpy as np
from scipy import constants as cons
sys.path.append("..")

from tfs_file import TfsFile

from numba import njit, float64, int16

@njit(float64[:](float64, float64, float64, float64, float64, float64, 
                 float64, float64, float64, float64, float64, float64),
      locals=dict(
        maxdec=int16, ns=int16,
        a=float64, b=float64, am=float64, c1=float64, c2=float64, c3=float64, c1y=float64, 
        c2y=float64, chy=float64, cx=float64, cy=float64, cl=float64, r1=float64,
        cscale=float64, chklog=float64, cprime=float64, ccy=float64,
        zintl=float64, zintx=float64, zinty=float64,
        td1=float64, td2=float64, tl1=float64, tl2=float64, 
        tx1=float64, tx2=float64, ty1=float64, ty2=float64,
        al=float64, bl=float64, h=float64, aloop=float64,
        term=float64, func=float64, polyl=float64, polyx=float64, polyy=float64, 
        suml=float64, sumx=float64, sumy=float64,
        cof=float64, f=float64, alam=float64, phi=float64, phiy=float64, 
        tmpl=float64, tmpx=float64, tmpy=float64, 
        onetominus20=float64, tstlog=float64, power=float64, test=float64    
    ))
def twsint(gammas, betax, betay, alx, aly, dx, dpx, dy, dpy, ex, ey, sige):
    # !----------------------------------------------------------------------*
    # ! Purpose:                                                             *
    # !   Subroutine uses Simpson's rule integration                         *
    # !   to calculate Bjorken/Mtingwa integrals (eqn. 3.4)                  *
    # !   Particle Accelerators 13, 115 (1983)                               *
    # !                                                                      *
    # !   The expressions found in Conte/Martini                             *
    # !   Particle Accelerators 17, 1 (1985) contain two false               *
    # !   terms in the expression for tau_x which have been corrected        *
    # !   in this version of MADX;                                           *
    # !   contributions from vertical dispersion were also added;            *
    # !   AB Note by Frank Zimmermann be published (2005)                    *
    # !                                                                      *
    # !                                                                      *
    # !   Integrals are broken into decades to optimize speed.               *
    # !                                                                      *
    # !   For the VAX, values may not exceed 10**33, therefore TSTLOG=33     *
    # !   For the IBM, values may not exceed 10**74, therefore TSTLOG=74     *
    # !   (PMG, March 1988)                                                  *
    # !                                                                      *
    # !   The integral is split into MAXDEC decades with NS steps /decade.   *
    # !   TEST is used for testing convergence of the integral               *
    # ! Input:                                                               *
    # !   BETAX     (real)    Horizontal beta.                               *
    # !   BETAY     (real)    Vertical beta.                                 *
    # !   ALX       (real)    Horizontal alpha.                              *
    # !   ALY       (real)    Vertical alpha.                                *
    # !   DX        (real)    Horizontal dispersion.                         *
    # !   DPX       (real)    Derivative of horizontal dispersion.           *
    # !   DY        (real)    Vertical dispersion.                           *
    # !   DPY       (real)    Derivative of vertical dispersion.             *
    # ! Output:                                                              *
    # !   TXI       (real)    Horizontal rate / const.                       *
    # !   TYI       (real)    Vertical rate / const.                         *
    # !   TLI       (real)    Longitudinal rate / const.                     *
    # !----------------------------------------------------------------------*
    zero =0.; one=1.; two=2.; three=3.0; four=4.0; six=6.0; ten =10.
    maxdec=30
    ns=50
  
    onetominus20=1e-20
    tstlog=74e0
    power=-2./3.
    test=1e-7
    
    coeff = [2e0, 4e0]
  
    phi    = dpx + (alx * dx / betax)
    phiy   = dpy + (aly * dy / betay)
    am     = one
    c1     = (gammas * dx)**2 / (ex * betax)
    c1y    = (gammas * dy)**2 / (ey * betay)
    c3     = betax / ex
    c2     = c3 * (gammas*phi)**2
    cx     = c1 + c2
    cl     = am * (gammas/sige)**2
    cy     = betay / ey
    c2y    = cy * (gammas*phiy)**2
    chy    = c1y + c2y
    r1     = three / cy
    a      = cx + cl + chy + c3 + cy
    # !--- corrected b 23.02.2011 
    b      = (c3 + cy) * (c1 + cl+c1y) + cy * c2 + c3 * c2y+ c3 * cy
    
    # !---- Define CPRIME=C*CSCALE to try to keep the value.
    # !     small enough for the VAX in single precision or
    # !     IBM in double precision.
    # !     Test LOG(C) to see if it needs scaling
    cscale = one
    chklog = np.log10(c3) + np.log10(cy) + np.log10(c1 + cl)
    if (chklog > tstlog): cscale = 10**(tstlog-chklog)
    cprime = c3 * cy * cscale * (c1 + cl + c1y)
  
    # !---- Split integral into decades, with NS steps per decade.
    # !     variables to save integral segments
    zintl  = zero
    zintx  = zero
    zinty  = zero
  
    # !---- Constants for integration loop.
    # !     To keep the numbers reasonable, the numerator is
    # !     scaled by 1/CPRIME and the denominator by 1/CPRIME**2.
    # !     The extra factor of CPRIME is accounted for after integrating
    ccy    = cprime**power
    td1    = (a - cy) * ccy
    td2    = one / (np.sqrt(ccy) * cscale * cy)
    tl1    = (two * a - three *cy - three * c3) / cprime
    tl2    = (b - three * c3 * cy ) / cprime
    # !--- corrected ty1 23.02.2011 
    ty1    = (-a + three*cy - chy - chy/cy*(c3 - two*gammas**2/sige**2) \
              + two*chy*(cx+chy)/cy + six*c2y) / cprime
    # !--- corrected ty2 23.02.2011 
    ty2    = (b - c1y*(c3+cy) + chy*(cy+chy) + \
              chy*ey*(one/ey + betax/(betay*ex)) * gammas**2/sige**2 \
                - chy*betax/ex*four + (one+(betax*ey)/(betay*ex))*cx*chy \
                    + (chy**2)*(betax*ey)/(betay*ex) - chy*ey*c2*c3/betay \
                        - c2y*(cy+c3+chy) + three*c3*(two*c2y+c1y)) / cprime \
        - r1 / cscale

    # !--- corrected tx1 23.02.2011 
    tx1    = (two*(a-c3-cy)*(cx-c3) - cy*cx \
         + c3*(c1y + six*c2 + c2y + two*c3 + cl - cy)) / cprime
    # !--- corrected tx2 23.02.2011 
    tx2    = (c3 + cx) * ( (b - c1y * (c3 + cy)) / cprime ) \
       - six / cscale + three*c3*cy*(cl/cprime) \
       + ( six*c3*cy*c1y + (betay/ey + betax/ex)*chy*cx + \
       chy*(c3**2-two*cy*c3)-c2y*cx*(cy+c3)+(two*cy*c3-c3*c3)* c2y ) / cprime

    al  = zero
    bl  = ten
    test_loop = True
    iloop = 0

    while (test_loop and (iloop < maxdec)):
        if iloop > 0:
            al = bl
            bl = bl*ten
        h = (bl - al) / ns
        aloop = al
     
        # !---- Evaluate Simpson's rule summation for one interval.
        # !     The integrand is calculated in the loop itself
        if (np.abs(cy+aloop) > onetominus20):
            term = np.sqrt(ccy*((aloop*ccy*aloop+td1*aloop+td2)*(cy+aloop) + aloop*c2y*(c3-cy)*ccy))
        else:
            term = np.sqrt((cy+aloop)*ccy) * np.sqrt((aloop*ccy*aloop+td1*aloop+td2))
        func = np.sqrt(aloop) / term**3
        polyl = tl1 * aloop + tl2
        polyx = tx1 * aloop + tx2
        polyy = ty1 * aloop + ty2
        suml = func * polyl
        sumx = func * polyx
        sumy = func * polyy
     
        for iiz in np.arange(ns):
            alam = aloop + (iiz+1) * h
            cof = coeff[iiz % 2]
            if (abs(cy+alam) > onetominus20):
                term = np.sqrt((cy+alam)*ccy) * \
                    np.sqrt((alam*ccy*alam+td1*alam+td2)+alam*c2y*(c3-cy)*ccy/(cy+alam))
            else:
                term = np.sqrt((cy+alam)*ccy)*np.sqrt((alam*ccy*alam+td1*alam+td2))
            f = np.sqrt(alam) / term**3
            polyl = tl1 * alam + tl2
            polyx = tx1 * alam + tx2
            polyy = ty1 * alam + ty2
      
            suml = suml + cof * f * polyl
            sumx = sumx + cof * f * polyx
            sumy = sumy + cof * f * polyy
     
        suml = suml - f * polyl
        sumx = sumx - f * polyx
        sumy = sumy - f * polyy
        tmpl = (suml / three) * h
        tmpx = (sumx / three) * h
        tmpy = (sumy / three) * h
        zintl = zintl + tmpl
        zintx = zintx + tmpx
        zinty = zinty + tmpy
        iloop += 1
     
        # !---- Test to see if integral has converged.
        test_loop= ( (abs(tmpl/zintl) > test) or \
             (abs(tmpx/zintx) > test) or \
             (abs(tmpy/zinty) > test))

    if test_loop:
      # print(tmpl, zintl, tmpx, zintx, tmpy, zinty, test)
    
      print("Bjorken/Mtingwa integrals did not converge in ",maxdec, " decades.")
      raise ValueError('TWSINT: ', 'Problem with TWSINT, program stopped ')


    # !---- Divide answers by cprime to account for scaling.
    txi    =      (zintx / cprime)
    tli    = cl * (zintl / cprime)
    tyi    = cy * (zinty / cprime)  
    return np.array([txi, tli, tyi])

@njit
def twsintall(gammas, betaxs, betays, alxs, alys, dxs, dpxs, dys, dpys, ex, ey, sige):
    n = len(betaxs)
    results = [
        twsint(gammas, betaxs[i], betays[i], alxs[i], alys[i], dxs[i], dpxs[i],
               dys[i], dpys[i], ex, ey, sige)
        for i in np.arange(n)
        ]
    return results

class IBS:
    # !----------------------------------------------------------------------*
    # ! Purpose:                                                             *
    # !   INTRABEAM SCATTERING, IBS Command                                  *
    # !   These routines are a much reduced version of IBS as taken          *
    # !   from the program ZAP, written by M. Zisman.                        *
    # !   One should refer to the ZAP USERS MANUAL LBL-21270 UC-28.          *
    # ! Attribute:                                                           *
    # !   TABLE     (name)    Name of Twiss table.                           *
    # !----------------------------------------------------------------------*
        
    # ! ************* Get the parameters for the common blocks *************
    # ! *************         /machin/ and /beamdb/            *************
  
    # ! NOTE:
    # !****************************************************************
    # ! Sige is the dE/E. dp/p needed as input for the IBS calculations
    # ! dp/p= (dE/E)/beta**2
    # !*****************************************************************
  
                    
    # ! NOTE by F.A & F.Z
    # ! ************************************************************************************
    # ! Added 16.01.2012 to check if the twiss is taken at the center (testtype=2) or the 
    # ! exit (testtype=1) of the elements.
    # ! If testtype=1 linear interpolation is used to calculate the twiss at the center of 
    # ! the elements.
    # !*************************************************************************************
    def __init__(self, file_in, radiate=False, verbose=True):
        if isinstance(file_in, TfsFile):
            self.tfs_file = file_in
        else:
            self.tfs_file = TfsFile(file_in)
        self.tfs_file.make_centre()
        self.verbose = verbose
        self.radiate = radiate
        two=2.
        for key, val in self.tfs_file.params.items():
            setattr(self, key, val)
        self.data = self.tfs_file.data
        self.freq0 = cons.c/self.length*1e-6
        self.arad = 1./4/np.pi/cons.epsilon_0*cons.e/self.mass*1e-9
        self.fbch = 1 if self.sigt > 0 else 0
        
        self.dels = self.data["l"]
        self.sdum = self.data["s"]
        self.betax  = self.data["betx"]
        self.betay  = self.data["bety"]
        self.alx  = self.data["alfx"]
        self.aly  = self.data["alfy"]

        self.beta = np.sqrt(1-1/self.gamma**2)
        self.pc = np.sqrt(self.gamma**2-1)*self.mass
        self.dx  = self.data["dx"]*self.beta
        self.dpx  = self.data["dpx"]*self.beta
        self.dy  = self.data["dy"]*self.beta
        self.dpy  = self.data["dpy"]*self.beta

        self.bxbar  = np.sum(self.betax * self.dels) / self.length
        self.bybar  = np.sum(self.betay * self.dels) / self.length
        self.alxbar = np.sum(self.alx * self.dels) / self.length
        self.alybar = np.sum(self.aly * self.dels) / self.length
        self.bxinv  = np.sum(1/self.betax * self.dels) / self.length
        self.byinv  = np.sum(1/self.betay * self.dels) / self.length
        self.dxbar  = np.sum(self.dx * self.dels) / self.length
        self.dpxbr  = np.sum(self.dpx * self.dels) / self.length
        self.dybar  = np.sum(self.dy * self.dels) / self.length
        self.dpybr  = np.sum(self.dpy * self.dels) / self.length
        
        # !*---- Calculate weighted average in region of non-zero DX's.
        # !     These values are used to calculate "average" ring lifetimes
        # !     in TWSINT.
        loc_arr = self.data[self.data["dx"] != 0]
        self.wnorm = np.sum(loc_arr["l"])
        self.bywtd = np.sum(loc_arr["l"]/np.sqrt(loc_arr["bety"]))
        self.alxwtd = np.sum(loc_arr["l"]*loc_arr["alfx"])
        self.alywtd = np.sum(loc_arr["l"]*loc_arr["alfy"])

        self.bywtd  /= self.wnorm
        self.bywtd  = 1 / self.bywtd**2
        self.alxwtd /= self.wnorm
        self.alywtd /= self.wnorm

        self.dxwtd = np.sum(loc_arr["l"]*loc_arr["dx"])
        self.dpxwtd = np.sum(loc_arr["l"]*loc_arr["dpx"])
        self.dywtd = np.sum(loc_arr["l"]*loc_arr["dy"])
        self.dpywtd = np.sum(loc_arr["l"]*loc_arr["dpy"])
        self.hscwtd = np.sum(loc_arr["l"]*np.sqrt(
            loc_arr["betx"]*loc_arr["dpx"]**2+\
                (1+loc_arr["alfx"]**2)/loc_arr["betx"]*loc_arr["dx"]**2+\
                two*loc_arr["alfx"]*loc_arr["dx"]*loc_arr["dpx"]))
        self.hscwtdy = np.sum(loc_arr["l"]*np.sqrt(
            loc_arr["bety"]*loc_arr["dpy"]**2+\
                (1+loc_arr["alfy"]**2)/loc_arr["bety"]*loc_arr["dy"]**2+\
                two*loc_arr["alfy"]*loc_arr["dy"]*loc_arr["dpy"]))
      
        self.dxwtd  /= self.wnorm
        self.dpxwtd /= self.wnorm
        self.dywtd  /= self.wnorm
        self.dpywtd /= self.wnorm
        self.hscwtd = (self.hscwtd/self.wnorm)**2
        self.hscwtdy = (self.hscwtdy/self.wnorm)**2
        self.beteff = self.dxwtd**2 / self.hscwtd
        if (self.hscwtdy != 0.):
           self.beteffy = self.dywtd**2 / self.hscwtdy
        else:
           self.beteffy = self.bywtd

        self.growth_rate()

    def update(self, gamma=None, energy=None, 
               ex=None, ey=None, sige=None, sigt=None):
        to_update = False
        new_ener = False
        old_beta = self.beta
        if gamma is not None:
            self.gamma = gamma
            self.beta = np.sqrt(1-1/gamma**2)
            self.energy = gamma*self.mass
            self.pc = np.sqrt(gamma**2-1)*self.mass
            to_update = True
            new_ener = True
        elif energy is not None:
            self.energy = energy
            gamma = energy/self.mass
            self.gamma = gamma
            self.beta = np.sqrt(1-1/gamma**2)
            self.pc = np.sqrt(gamma**2-1)*self.mass
            to_update = True
            new_ener = True
        if new_ener:
            fac = self.beta/old_beta
            self.dx  *= fac
            self.dpx  *= fac
            self.dy  *= fac
            self.dpy  *= fac
            self.dxbar  *= fac
            self.dpxbr  *= fac
            self.dybar  *= fac
            self.dpybr  *= fac
            self.dxwtd *= fac
            self.dpxwtd *= fac
            self.dywtd *= fac
            self.dpywtd *= fac
            self.hscwtd *= fac**2
            self.hscwtdy *= fac**2
          
            self.dxwtd  *= fac
            self.dpxwtd *= fac
            self.dywtd  *= fac
            self.dpywtd *= fac
        if ex is not None:
            self.ex = ex
            to_update = True
        if ey is not None:
            self.ey = ey
            to_update = True
        if sige is not None:
            self.sige = sige
            to_update = True
        if sigt is not None:
            self.sigt = sigt
            self.fbch = 1 if self.sigt > 0 else 0
            to_update = True
        self.et = self.sige*self.sigt
        if to_update: self.growth_rate()
        
    def growth_rate(self):
        self.taus = np.array(twsintall(self.gamma, self.betax, self.betay, self.alx, 
                              self.aly, self.dx, self.dpx, self.dy, self.dpy, 
                              self.ex, self.ey, self.sige))
        self.taux = np.sum(self.taus[:,0]*self.dels)/self.length
        self.taul = np.sum(self.taus[:,1]*self.dels)/self.length
        self.tauy = np.sum(self.taus[:,2]*self.dels)/self.length
    
        # ! ********** Compute beam sizes with average betas ************
    
        self.sigx = np.sqrt(self.ex * self.bxbar + (self.dxbar * self.sige)**2)
        self.sigy = np.sqrt(self.ey * self.bybar + (self.dybar * self.sige)**2)
 
        if self.verbose:
            self.enprgl()
            self.enprem()
        # self.cavprt()
        # ! ************************************************************
    
        # !---- Integral for averaged quantities.
        self.txbar,self.tybar,self.tlbar = twsint(self.gamma, self.bxbar, self.bybar, self.alxbar, 
                                   self.alybar, self.dxbar, self.dpxbr, 
                                   self.dybar, self.dpybr, 
                                   self.ex, self.ey, self.sige)
    
        # !---- Integral for effective quantities.
        self.txwtd,self.tywtd,self.tlwtd = twsint(self.gamma, self.beteff, self.beteffy, 
                                   self.alxwtd, self.alywtd, 
                                   self.dxwtd, self.dpxwtd, 
                                   self.dywtd, self.dpywtd, 
                                   self.ex, self.ey, self.sige)
    
        # !---- Calculate the Coulomb logarithm.
        # cst = twclog(self.bxbar, self.bybar, self.dxbar, self.dybar, 
        #              self.fbch, self.charge, self.gamma, 
        #              self.ex, self.ey, self.sige, self.sigt, 
        #              self.npart, self.length, self.mass, self.arad, 
        #              self.bcurrent)
        cst = self.twclog()

        # !---- Output averaged values.
        self.tauxm1, self.taulm1, self.tauym1 = self.taux*cst, self.taul*cst, self.tauy*cst
        self.txbarm1, self.tlbarm1, self.tybarm1 = self.txbar*cst, self.tlbar*cst, self.tybar*cst
        self.txwtdm1, self.tlwtdm1, self.tywtdm1 = self.txwtd*cst, self.tlwtd*cst, self.tywtd*cst
        
        self.taux, self.taul, self.tauy = 1./self.tauxm1, 1./self.taulm1, 1./self.tauym1 
        self.txbar, self.tlbar, self.tybar = 1./self.txbarm1, 1./self.tlbarm1, 1./self.tybarm1 
        self.txwtd, self.tlwtd, self.tywtd = 1./self.txwtdm1, 1./self.tlwtdm1, 1./self.tywtdm1 
        
        if self.verbose: self.print_growth_rate()   

    def print_growth_rate(self):
        # !---- Output (weighted) average values.
        print()
        print(" Ring average values (m) ")
    
        print('     betx   = {:13.5e}    beyx   = {:13.5e}    Dx  = {:13.5e}    Dy  = {:13.5e}'.format(
            self.bxbar, self.bybar, self.dxbar, self.dybar))
    
        print('     alfx   = {:13.5e}    alfx   = {:13.5e}    Dpx = {:13.5e}    Dpy = {:13.5e}'.format(
            self.alxbar, self.alybar, self.dpxbr, self.dpybr))
    
        print(f'     1/betx = {self.bxinv:13.5e}    1/bety = {self.byinv:13.5e}')
                
        print()
        print('     (Weighted) average rates (1/sec):') 
        print(f'     Longitudinal= {self.taulm1:15.6e}')
        print(f'     Horizontal  = {self.tauxm1:15.6e}')
        print(f'     Vertical    = {self.tauym1:15.6e}')
        print()
        print('     (Weighted) average lifetimes (sec):') 
        print(f'     Longitudinal= {self.taul:15.6e}')
        print(f'     Horizontal  = {self.taux:15.6e}')
        print(f'     Vertical    = {self.tauy:15.6e}')

    def twclog(self):
    # !----------------------------------------------------------------------*
    # ! Purpose:                                                             *
    # !   Calculation of Coulomb logarithm (and print)                       *
    # !   based on the formulae in AIP physics vade mecum p.264 (1981)       *
    # ! Input:                                                               *
    # !   BXBAR     (real)    Average horizontal beta.                       *
    # !   BYBAR     (real)    Average vertical beta.                         *
    # ! Output:                                                              *
    # !   CONST     (real)    Constant in eq. (IV.9.1), ZAP user's manual.   *
    # !----------------------------------------------------------------------*

        bxbar = self.bxbar; bybar = self.bybar; dxbar = self.dxbar; 
        dybar = self.dybar; fbch = self.fbch; charge = self.charge;
        gammas = self.gamma; 
        ex = self.ex; ey = self.ey; sige = self.sige; sigt = self.sigt
        parnum = self.npart; circ = self.length; amass = self.mass;
        arad = self.arad; currnt = self.bcurrent
    
        ot2=1e2; ft8=5e8;# ot5=1e5; ttm3=2e-3
        fac1=743.4e0; fac2=1.44e-7
        zero =0.; two=2.; four=4.0; eight=8.; 
        
        # !---- Calculate transverse temperature as 2*P*X',
        # !     i.e., assume the transverse energy is temperature/2.
        qion   = np.abs(charge)
        en0 = gammas*amass
        # etrans = ft8 * (gammas * en0 - amass) * (ex / bxbar)
        etrans = ft8 * self.pc**2/amass * (ex / bxbar)
        # etrans = ft8 * self.pc**2/amass * (ex * self.bxinv + ey * self.byinv)
        tempev = two * etrans
        
        # !---- Calculate beam volume to get density (in cm**-3).
        sigxcm = ot2 * np.sqrt(ex * bxbar + (dxbar * sige)**2)
        sigycm = ot2 * np.sqrt(ey * bybar + (dybar * sige)**2)
        sigtcm = ot2 * sigt
        if (fbch):
           vol    = eight * np.sqrt(np.pi**3) * sigxcm * sigycm * sigtcm
           densty = parnum / vol
        else:
           vol    = four * np.pi * sigxcm * sigycm * ot2 * circ
           densty = parnum / vol
           
        # !---- Calculate RMAX as smaller of SIGXCM and DEBYE length.
        debyel = fac1 * np.sqrt(tempev/densty) / qion
        rmax   = min(sigxcm,debyel)
        
        # !---- Calculate RMIN as larger of classical distance of closest approach
        # !     or quantum mechanical diffraction limit from nuclear radius.
        rmincl = fac2 * qion**2 / tempev
        # rminqm = cons.hbar*cons.c*ot5 / (two*np.sqrt(1e-3*tempev*amass))
        # rminqm = cons.hbar*cons.c*ot5 / (two*np.sqrt(1e-3*tempev*amass))
        rminqm = cons.hbar*cons.c / (two*cons.e*np.sqrt(tempev*amass*1e9))*100
        rmin   = max(rmincl,rminqm)
        coulog = np.log(rmax/rmin)
        betas = self.beta
        if (fbch):
            cst = parnum * coulog * arad**2 * cons.c / \
                (eight * np.pi * betas **3 * gammas**4 * ex * ey * sige * sigt)
            cbunch = qion * parnum * cons.e * betas * cons.c / circ
        else:
            cst = parnum * coulog * arad**2 * cons.c / \
                 (four * np.sqrt(np.pi) * betas **3 * gammas**4 * ex * ey * sige * circ)
        
        if self.verbose:
            print()
            print("     CONST               = {0:14.6e}".format(cst))
            print()
            
            print('     ENERGY              = {:14.6f}  GeV'.format(en0))
            print('     BETA                = {:14.6f}'.format(betas))
            print('     GAMMA               = {:14.3f}'.format(gammas))
            print('     COULOMB LOG         = {:14.3f}'.format(coulog))
                    
            print('     X-emittance         = {:14.6e} m*rad'.format(ex))
            print('     Y-emittance         = {:14.6e} m*rad'.format(ey))
            
            if (fbch):
               print('     Momentum spread     = {:14.6e}'.format(sige))
               print('     Bunch length        = {:14.6f} m'.format(sigt))
               print('     Particles per bunch = {:14.6e}'.format(parnum))
               print('     Bunch current       = {:14.6e} A'.format(cbunch))
            else:
               print('     Momentum spread     = {:14.6e}'.format(sige))
               print('     Bunch current       = {:14.6f} A'.format(currnt))
 
        # !---- Print warning here if Coulomb logarithm gave bad results.
        # !     Usually this error is due to a starting guess far from
        # !     the equilibrium value.
        if (coulog < zero):
           raise ValueError('TWCLOG: ', 'Coulomb logarithm gives invalid result --- check input parameters.')
        
        self.cst = cst           
        return cst

    def enprgl(self):
      # !----------------------------------------------------------------------*
      # ! Purpose:                                                             *
      # !   Print global data for machine.                                     *
      # !----------------------------------------------------------------------*
      
      radiate = self.radiate
      one = 1.0
    
      # !---- Global parameters.
      gamtr = 0.
      if (self.alfa != 0.): 
          gamtr = np.sign(self.alfa) * np.sqrt( 1./ np.abs(self.alfa))
    
      t0 = one / self.freq0
      eta = self.alfa - one / self.gamma**2
      
      print()
      print(" Global parameters for the machine: ")
      print()
    
      print(f"radiate = {radiate}:")
      print('      C         {:14.6f} m              f0        {:14.6f} MHz            T0        {:14.6f} microseconds'.format(
          self.length, self.freq0, t0))
      print('      alfa      {:18.6e}            eta       {:18.6e}            gamtr     {:14.6f}'.format(
          self.alfa, eta, gamtr))
      print('      Bcurrent  {:14.6f} A/bunch        Kbunch    {:3d}                    Npart     {:18.6e}'.format(
          self.bcurrent, int(self.kbunch), self.npart))
      print('      E         {:14.6f} GeV            gamma     {:14.6f}                beta      {:14.6f}'.format(
          self.energy, self.gamma, self.beta))

    def enprem(self):
      # !----------------------------------------------------------------------*
      # ! Purpose:                                                             *
      # !   Print emittances and sigmas.                                       *
      # !----------------------------------------------------------------------*

      ten6p = 1e6
      ten3p = 1e3
      print()
      print(" Emittances:")
      print()
      print("      Ex        {:16.6e} pi*mm*mrad     sigx      {:14.6f} mm".format(
          ten6p*self.ex, ten3p*self.sigx))
      print("      Ey        {:16.6e} pi*mm*mrad     sigy      {:14.6f} mm".format(
          ten6p*self.ey, ten3p*self.sigy))
      print("      Et        {:16.6e} pi*mm*mrad     sigt      {:14.6f} mm             sigE      {:14.6f} 1/1000".format(
          ten6p*self.et, ten3p*self.sigt, ten3p*self.sige))

    # def cavprt(self):
    #   lg = get_string('sequence ', 'name ', sequ_name)
    #   if (lg .gt. 0) write(*,'("sequence name: ",a/)') sequ_name(:lg)
    #   i = restart_sequ()
    
    #   do
    #      if (node_value('mad8_type ') .eq. code_rfcavity) then
    #         lg = get_string('element ', 'name ', el_name)
    #         el = node_value('l ')
    #         rfv = node_value('volt ')
    #         rff = node_value('freq ')
    #         rfl = node_value('lag ')
    #         deltap = get_value('probe ','deltap ')
    #         print '(a,5g14.6)', el_name(:lg), el, rfv, rff, rfl, deltap
    #      endif
    #      if  (advance_node().eq.0) exit
    #   end do
    
    # end subroutine cavprt

if __name__ == "__main__":
    file_in = "../optics_4IPs_PA31_withRF/FCCee_heb_9090.tfs"
    myIBS = IBS(file_in)
    
    test_dtype = [
        ("name", "<U50"), ("s",  float), ("dels", float), 
        ("tli", float), ("txi", float),  ("tyi", float),
        ("betx", float), ("alfx", float), ("dx", float), ("dpx", float), 
        ("bety", float), ("alfy", float), ("dy", float), ("dpy", float)
        ]
    arr_fmt = "%20s " + " ".join(["%14.6e"]*(len(test_dtype)-1))
    arr_test = np.zeros(
        len(myIBS.betax), dtype=test_dtype)
    arr_test["name"] = myIBS.tfs_file.data["name"]
    arr_test["s"] = myIBS.sdum
    arr_test["dels"] = myIBS.dels
    arr_test["tli"] = myIBS.taus[:,1]
    arr_test["txi"] = myIBS.taus[:,0]
    arr_test["tyi"] = myIBS.taus[:,2]
    arr_test["betx"] = myIBS.betax
    arr_test["bety"] = myIBS.betay
    arr_test["alfx"] = myIBS.alx
    arr_test["alfy"] = myIBS.aly
    arr_test["dx"] = myIBS.dx
    arr_test["dy"] = myIBS.dy
    arr_test["dpx"] = myIBS.dpx
    arr_test["dpy"] = myIBS.dpy
    np.savetxt("test.dat", arr_test, fmt=arr_fmt)

