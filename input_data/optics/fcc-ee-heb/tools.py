#!/usr/bin/python3
# -*- coding: utf-8 -*-

"""
This is a tool class to generate a set of MADX-X files for the HEB.
author: Antoine Chance
email: antoine.chance@cea.fr
"""

import os
import numpy as np
import sys
import scipy.constants as cons

#------- Physical constants ------------
clight = cons.c #speed of light in vacuum in m/s
_increm = 0

def myprint(txt="",lower=True,addprint=False,out=sys.stdout,end="\n",
            *arg,**kw):
    """
    Function to print with my own options
    """
    global _increm    
    if out is not None:
        func = out.write
    else:
        content = "\n"
        func = lambda x: content.append(x)
    txt = txt.replace("\n ","\n")
    for lin in txt.split("\n"):
        line = " ".join(str(lin).split())
        if lower: line = line.lower()
        if addprint:
            func("""{0}print, text="{1}";{2}""".format(
                "".join(_increm*["   "]),line,end))
        else:
            if len(line)==0:
                func(end)
            elif (line[0]=="}"):
                func("{0}{1}{2}".format("".join((_increm-1)*["   "]),
                                             line,end))
            else:
                func("{0}{1}{2}".format("".join(_increm*["   "]),
                                             line,end))
            _increm += line.count("{")
            _increm -= line.count("}")
        if out is None: return "\n".join(content)
        #out.write(txt+end)

def print_sep(txt="",car_sep="*"):
    """
    Returns a separation line with txt centered in the line
    """
    return "!{{0:{0}^70}}".format(str(car_sep)[0]).format(str(txt).upper())

def exec_madx(cmd):
    os.system(cmd)
    return 1

def FODO_param(Lp,ang_tot=0.,mux=0.25, muy=0.25):
    """
    Computes the Twiss parameters for a FODO cell with the thin lens approximation
    see Handbook of Accelerator Physics and Engineering, A. Chao et al., p76

    Inputs:
    Lp : FODO cell length
    ang_tot : total deflection angle of the FODO cell
    mux : hor. phase advance of the FODO cell
    muy : vert. phase advance of the FODO cell

    Outputs:
    betx_min : min. hor. betatron function in the FODO cell
    betx_max : max. hor. betatron function in the FODO cell
    bety_min : min. vert. betatron function in the FODO cell
    bety_max : max. vert. betatron function in the FODO cell
    Dmin     : min. hor. dispersion function
    Dmax     : max. hor. dispersion function
    csix     : hor. natural chromaticity of the FODO cell
    csiy     : vert. natural chromaticity of the FODO cell
    f1       : focal length of the focusing QPole
    f2       : focal length of the defocusing QPole
    KSX1     : integrated sextupole strength to correct the natural chromaticity
    KSX2     : integrated sextupole strength to correct the natural chromaticity
    """
    phi = 0.5*ang_tot
    twopi = 2.*np.pi
    cx = np.cos(mux*twopi)
    cy = np.cos(muy*twopi)
    sx = np.sin(mux*twopi)
    sy = np.sin(muy*twopi)
    cx2 = cx*cx
    root = np.sqrt(32.+cx2+(cy-16)*cy-2*cx*(8+cy))
    den = 8.*(2-cx-cy)
    f1 = Lp*(cx-cy+root)/den
    f2 = Lp*(-cx+cy+root)/den
    betx_max = Lp*(1.+Lp/4/f2)/sx
    betx_min = Lp*(1.-Lp/4/f1)/sx
    bety_max = Lp*(1.+Lp/4/f1)/sy
    bety_min = Lp*(1.-Lp/4/f2)/sy
    Dmax = f1*phi*(8.*f2+Lp)/(Lp-4*f1+4*f2)
    Dmin = f2*phi*(8.*f1-Lp)/(Lp-4*f1+4*f2)
    csix = -1./4/np.pi*(betx_max/f1-betx_min/f2)
    csiy = -1./4/np.pi*(bety_max/f2-bety_min/f1)
    den = Dmin*Dmax*(betx_max*bety_max-betx_min*bety_min)
    if den == 0:
        KSX1 = 0.
        KSX2 = 0.
    else:
        KSX1 = (-bety_max*csix-betx_min*csiy)*Dmin/den*np.pi
        KSX2 = (bety_min*csix+betx_max*csiy)*Dmax/den*np.pi
    return {
        "betx_min": betx_min,
        "betx_max": betx_max,
        "bety_min": bety_min,
        "bety_max": bety_max,
        "Dmin": Dmin,
        "Dmax": Dmax,
        "csix": csix,
        "csiy": csiy, 
        "f1": f1, 
        "f2": f2,
        "ksx1": KSX1, 
        "ksx2": KSX2
        }

def test_matching(file_input, tolerance=1e-12):
    """
    Returns True if the matching was successful in MADX
    """
    OK_match= True
    list_val=[]
    with open(file_input,"r") as file_data:
        for line in file_data:
    #            if "Final Penalty Function" in line:
            if "tar_tmp" in line:
                val_match=line.split()[2]
                list_val.append("val_match="+val_match)
                try:
                    if abs(float(val_match))>tolerance:
                        OK_match= False
                except:
                    val_match=line.split()[2]
    #                val_match=float(line.split()[-1])
    print("\n".join(list_val))
    return OK_match

