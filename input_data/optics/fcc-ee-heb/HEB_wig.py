# -*- coding: utf-8 -*-
"""
Created on Wed May  28 16:43:23 2021

@author: Herve de Grandsaignes
@email: herve.degrandsaignes@cea.fr
"""


import numpy as np

from tools import myprint, print_sep
from sequence import Pos_seq

class HEBWig(object):
    default_values = {
        "l_pole" : 0.09, #0.095 m
        "l_sep" : 0.02, 
        "B_pole" : 1.8, #T
        "width" : 0.035,
        "gap" : 0.05,
        "seqname":"fcc_heb",
        "l_ess": 2800,
        "l_sss": 2.5,
        "l_sss2": 2.0,
        "l_match": 75,
        "nb_poles" : 85 #79
        }
    
    def __init__(self, **kw):
        kw_def = dict(HEBWig.default_values)
        for attr, val in kw.items():
            if attr in kw_def:
                kw_def[attr] = val
            else:
                raise KeyError("{} is an invalid key value".format(attr))        
        for attr, val in kw_def.items():
            setattr(self, attr, val)
        npole = self.nb_poles
        self.l_wig = (npole+0.5)*self.l_pole+(npole-1)*self.l_sep

        
    def print_elements(self, **kw):
        myprint(print_sep(car_sep="="), **kw)
        myprint("! WIGGLER DEFINITION", lower=False, **kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint("""! - on-axis oscillation
! - optimised by T. Tydecks
! - calculations by B. Haerer
! - modified by Antoine Chance and Hervé de Grandsaignes d'Hauterives
! - IMPORTANT: DESIGN HAS BEEN MODIFIED TO FIT EQ EMITTANCE""", **kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint("! Definiton of variables", **kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint(print_sep(car_sep="-"), addprint=True, **kw)
        myprint("Wiggler parameters", addprint=True, **kw) 
        myprint(print_sep(car_sep="-"), addprint=True, **kw)
        myprint("""
    REAL CONST LPOLE_wig  = {l_pole};  ! m
    REAL CONST LDIST_wig  = {l_sep};  ! m
    REAL CONST width_wig    = {width};  ! m
    REAL CONST gap_wig    = {gap};  ! m
    REAL CONST Bpole_wig  = {Bpole};	! T
	INT CONST nb_pole_wig = {nb_poles};

    lambda_wig := 2*(LPOLE_wig+LDIST_wig);
    Bfield_wig := Bpole_wig/ cosh(pi*gap_wig/lambda_wig);
    E0_wig := BEAM->ENERGY*1e9; ! eV
    THETA_wig := LPOLE_wig * clight * Bfield_wig / E0_wig; ! rad
    value, E0_wig, lambda_wig, Bpole_wig, Bfield_wig, THETA_wig;
!
    rho_wig    := LPOLE_wig/THETA_wig;
	gammaL := BEAM->ENERGY/emass;
    omegac_wig := 3*clight*gammaL^3/2/rho_wig;
    Ec_wig     := hbar*1e9 * omegac_wig;			! hbar is in units of GeV*s -> Ec_wig now in eV
    value, rho_wig, omegac_wig, Ec_wig;
!
	L_Wig := (nb_pole_wig + 0.5) * LPOLE_wig + (nb_pole_wig - 1) * LDIST_wig;
	value, L_Wig;
    """.format(
    l_pole=self.l_pole, l_sep=self.l_sep, width=self.width, 
    gap=self.gap, Bpole=self.B_pole,
    nb_poles=self.nb_poles), **kw)
        myprint(print_sep(car_sep="-"), addprint=True, **kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint('! Undulator magnets', **kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint ('MBWIGP : TKICKER, L:=lpole_wig, HKICK:= THETA_wig, APERTYPE=rectangle, aperture={width_wig,0.5*gap};', **kw)
        myprint ('MBWIGN : TKICKER, L:=lpole_wig, HKICK:=-THETA_wig, APERTYPE=rectangle, aperture={width_wig,0.5*gap};', **kw)
        myprint ('MBWIG01 : TKICKER, L:=lpole_wig*0.25, HKICK:= THETA_wig*0.25, APERTYPE=rectangle, aperture={width_wig,0.5*gap};', **kw)
        myprint ('MBWIG02 : TKICKER, L:=lpole_wig*0.75, HKICK:=-THETA_wig*0.75, APERTYPE=rectangle, aperture={width_wig,0.5*gap};', **kw)
        myprint(print_sep(car_sep="-"), **kw)

    def writeWiggler(self, position, start=None, **kw):
        suf = "" if start is None else ", from={}".format(start)
        pos = position-0.5*self.l_wig+0.125*self.l_pole
        # pos = position-0.5*self.l_wig+0.25*self.l_pole
        myprint('INSTALL, element=MBWIG01, at={}{};'.format(pos, suf), **kw)
        #pos += 1.25*self.l_pole + self.l_sep
        pos += self.l_pole + self.l_sep
        # pos += 1.5*self.l_pole + self.l_sep
        myprint('INSTALL, element=MBWIG02, at={}{};'.format(pos, suf), **kw)
        #pos += 1.125*self.l_pole + self.l_sep
        pos += self.l_pole + self.l_sep
        # pos += 1.25*self.l_pole + self.l_sep
        for _ in np.arange((self.nb_poles-5)//2):
            myprint('INSTALL, element=MBWIGP, at={}{};'.format(pos, suf), **kw)
            pos += self.l_pole + self.l_sep
            myprint('INSTALL, element=MBWIGN, at={}{};'.format(pos, suf), **kw)
            pos += self.l_pole + self.l_sep
        myprint('INSTALL, element=MBWIGP, at={}{};'.format(pos, suf), **kw)
        pos += self.l_pole + self.l_sep
        # pos = position+0.5*self.l_wig-1.375*self.l_pole-self.l_sep
        # pos = position+0.5*self.l_wig-self.l_pole-self.l_sep
        myprint('INSTALL, element=MBWIG02, at={}{};'.format(pos, suf), **kw)
        # pos += 1.25*self.l_pole + self.l_sep
        pos += self.l_pole + self.l_sep
        # pos = position+0.5*self.l_wig
        myprint('INSTALL, element=MBWIG01, at={}{};'.format(pos, suf), **kw)
        myprint ('', **kw)
        return
       
    def write_sequence(self, seqname=None, start=None, **kw):
        if seqname is None: seqname = self.seqname
        myprint(print_sep(), **kw)
        myprint(print_sep(car_sep="-"), addprint=True, **kw)
        myprint(" INSTALL WIGGLERS", addprint=True, **kw)
        myprint(print_sep(car_sep="-"), addprint=True, **kw)
        myprint("length_match_wig = {};".format(self.l_match), **kw)
        myprint("separation_wig := (length_match_wig/2-L_SSS2-2*L_wig)/3;", 
                **kw)
        myprint("value, separation_wig;", **kw)
        separation_wig = (self.l_match/2-self.l_sss2-2*self.l_wig)/3
        myprint("""
                !
                use, sequence = {0};
                SEQEDIT, sequence={0};
                flatten;""".format(seqname), **kw)
        pos = self.l_sss2 + separation_wig + 0.5*self.l_wig
        self.writeWiggler(pos, start=start, **kw)
        pos += self.l_wig + separation_wig
        self.writeWiggler(pos, start=start, **kw)
        pos += self.l_wig + 2*separation_wig + self.l_sss2
        self.writeWiggler(pos, start=start, **kw)
        pos += self.l_wig + separation_wig
        self.writeWiggler(pos, start=start, **kw)
        
        pos = self.l_ess-self.l_sss - separation_wig - 0.5*self.l_wig
        self.writeWiggler(pos, start=start, **kw)
        pos -= self.l_wig + separation_wig
        self.writeWiggler(pos, start=start, **kw)
        pos -= self.l_sss2+self.l_wig + 2*separation_wig
        self.writeWiggler(pos, start=start, **kw)
        pos -= self.l_wig + separation_wig
        self.writeWiggler(pos, start=start, **kw)
        myprint ("""flatten;
                 ENDEDIT;
                 use, sequence = {0};""".format(seqname), **kw)
        myprint(print_sep(car_sep="="), **kw)

if __name__ == '__main__':
    myHEBWig = HEBWig() 
    with open("madx/wiggler_def.madx", 'w') as elementfile:
        myHEBWig.print_elements(out=elementfile)
    with open("madx/wiggler_insert_sec3.madx", 'w') as elementfile:
        myHEBWig.write_sequence(seqname="ESS_3", out=elementfile)
    with open("madx/wiggler_insert_sec7.madx", 'w') as elementfile:
        myHEBWig.write_sequence(seqname="ESS_7", out=elementfile)
