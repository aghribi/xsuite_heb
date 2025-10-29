# -*- coding: utf-8 -*-
"""
Created on Wed May  26 12:01:42 2021

@author: Herve de Grandsaignes
@email: herve.degrandsaignes@cea.fr
"""


#import sys
#import json
import numpy as np
import scipy.constants as cons
from tools import myprint, print_sep
from pathlib import Path

import yaml, json
#from pathlib import Path
#from dict_json import DictFCC

class HEBRf(object):
    default_values = {
        "circumference": 97749.3853565,
        "RF_cavities": [
            {
                "freq": 400e6,
                "L_cell": 0.375,
                "L_cavity": 3,
                "nb_cells": 4,
                "nb_cavity_module": 4,
                "gap_module": 0.3,
                "drift_cavity": 0.46875,
                "modules_half_cell": 5,
                "pos_cav": None
                },
            {
                "freq": 800e6,
                "L_cell": 0.1875,
                "L_cavity": 2.25,
                "nb_cells": 5,
                "nb_cavity_module": 4,
                "gap_module": 0.3,
                "drift_cavity": 0.46875,
                "modules_half_cell": 5,
                "pos_cav": None
                }                        
            ],
        "label_sec": None,
        "beam_modes": [
      {
         "injEnergy": 20000000000.0,
		 "name": "Z",
         "nbunch": 16640,
         "npart": 170000000000.0,
         "topEnergy": 45600000000.0,
         "topVoltage": [140.0, 0]
      },
      {
         "injEnergy": 20000000000.0,
 		 "name": "W",
         "nbunch": 2000,
         "npart": 150000000000.0,
         "topEnergy": 80000000000.0,
         "topVoltage": [750.0, 0]
      },
      {
         "injEnergy": 20000000000.0,
 		 "name": "H",
         "nbunch": 393,
         "npart": 150000000000.0,
         "topEnergy": 120000000000.0,
         "topVoltage": [2000.0, 0]
      },
      {
         "injEnergy": 20000000000.0,
 		 "name": "tt",
         "nbunch": 48,
         "npart": 230000000000.0,
         "topEnergy": 182500000000.0,
         "topVoltage": [2000.0, 8930.0]
      }
   ],
        "RF_sections": [[
            {"nmax": 9, "type": 0, "n": [0, 0, 9, 9]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 17, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 30, "type": 1, "n": [0, 0, 0, 30]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 24, "type": 1, "n": [0, 0, 0, 0]},
            {"nmax": 23, "type": 1, "n": [0, 0, 0, 0]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 30, "type": 1, "n": [0, 0, 0, 30]},
            {"nmax": 17, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 8, "type": 0, "n": [0, 0, 8, 8]},
            ],[
            {"nmax": 9, "type": 0, "n": [2, 7, 9, 9]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 17, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 30, "type": 1, "n": [0, 0, 0, 30]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 24, "type": 1, "n": [0, 0, 0, 0]},
            {"nmax": 23, "type": 1, "n": [0, 0, 0, 0]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 30, "type": 1, "n": [0, 0, 0, 30]},
            {"nmax": 17, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 1, "type": 0, "n": [0, 0, 0, 0]},
            {"nmax": 8, "type": 0, "n": [1, 6, 8, 8]},
            ]],
        "name_sections": ["INSERTION_3", "INSERTION_7"],
        "ref_pos": [None, None],
        "length_sss": 2.5, 
        "length_insertion": [2800, 2800],
        "length_sss2": 2, 
        "l_cell_ms": [75.0, 75.0],
        "l_cell": [101.75, 101.75],
        "ncell_ms": [1, 1],
        "ncell": [2, 2],
        "wrk_dir": "",
        "mode":0
        }
        
    def __init__(self, file_input=None, **kw):
        kw_def = dict(HEBRf.default_values)
        for attr, val in kw_def.items():
            setattr(self, attr, val)
        file_input = np.array(file_input, ndmin=1)
        file_input = np.append(file_input, [dict(kw)])
        for fin in file_input:
            if fin is None:
                data = {}
            elif isinstance(fin, dict):
                data = fin
            elif Path(fin).exists():
                try:
                    with open(fin, "r") as f:
                        data = json.load(f)
                        print(f"Load json file {fin}")
                except:
                    try:
                        with open(fin, "r") as f:
                            data = yaml.safe_load(f)
                            print(f"Load yaml file {fin}")
                    except:
                        raise yaml.ParserError(f"{fin} is an invalid file")    
                print("data", data)
            for attr, val in data.items():
                if attr in kw_def:
                    setattr(self, attr, val)
                else:
                    raise KeyError("{} is an invalid key value".format(attr))        
        frev = cons.c/self.circumference
        self.wrk_dir = Path(self.wrk_dir)
        for cav in self.RF_cavities:
            cav["harm"] = int(np.round(cav["freq"]/frev))
            if "cav_pos" not in cav.keys():
                cav["cav_pos"] = None
            cav["pos_cav_ref"] = cav["cav_pos"]
        self.modes = [m["name"] for m in self.beam_modes]
        self.set_mode(self.mode)


    def set_mode(self, mode):
        self.mode = mode
        for cav in self.RF_cavities:
            cav["pos_cav"] = cav["pos_cav_ref"]
        self.init_pos()
        
        for cav in self.RF_cavities:
            cav["nb_cavities"] = sum([len(x) for x in cav["pos_cav"]])
            cav["nb_cavities"] *= cav["nb_cavity_module"]
        
        name_mode = self.modes[self.mode]
        self.file_ele = self.wrk_dir/f"RFdef_mode{name_mode}.madx"
        self.file_seq = [
            self.wrk_dir/f"insertRF_{sec}_mode{name_mode}.madx"
            for sec in self.name_sections
            ]


    def init_pos(self):
        for i_cav, cav in enumerate(self.RF_cavities):
            cav["length_cm"] = cav["nb_cavity_module"]*cav["L_cavity"]
            cav["n_cm_cell"] = int(
                (0.5*self.l_cell[i_cav]-self.length_sss2)/\
                    (cav["length_cm"]+2*cav["gap_module"]))
        pos_cm = [
            [[] for _ in np.arange(len(self.RF_sections))] for _ in np.arange(len(self.RF_cavities))]
        for i_sec, sec in enumerate(self.RF_sections):
            pos_cell = self.ncell_ms[i_sec]*self.l_cell_ms[i_sec] + \
                (self.ncell[i_sec]-0.5)*self.l_cell[i_sec]
            pos = pos_cell
            print(pos_cell, self.ncell_ms[i_sec], self.l_cell_ms[i_sec], self.ncell[i_sec], self.l_cell[i_sec])
            i_rf = 0
            icm1 = -1
            l_insertion = self.length_insertion[i_sec]
            lcell = self.l_cell[i_sec]
            for i_pos, dic_pos in enumerate(sec):
                icm = dic_pos["type"]
                cav = self.RF_cavities[icm]
                lcm = cav["length_cm"]
                ncm = cav["n_cm_cell"]
                RFgapModules = cav["gap_module"]
                dRF = (0.5*lcell-self.length_sss2-ncm*lcm-2*(ncm-1)*RFgapModules)/2
                if i_pos == 0: pos += dRF
                if icm1 != icm: i_rf = 0
                is_left = (pos+0.5*lcell < (l_insertion-self.length_sss)/2)
                n = dic_pos["n"][self.mode]
                for i in np.arange(dic_pos["nmax"]):
                    if i_rf % ncm == 0:
                        pos_cell += 0.5*lcell
                        # pos = pos_cell + RFgapModules
                        pos = pos_cell + dRF
                    if is_left and i >= dic_pos["nmax"] -n:
                        pos_cm[icm][i_sec].append(pos)# + 0.5*lcm)
                    if not is_left and i < n:
                        pos_cm[icm][i_sec].append(pos)# + 0.5*lcm)
                    i_rf += 1
                    pos += 2*RFgapModules + lcm
                icm1 = icm
                # pos_cell += 0.5*self.l_cell
        for cav, pos in zip(self.RF_cavities, pos_cm):
            if cav["pos_cav"] is None: cav["pos_cav"] = pos
            
    def print_elements(self, mode=None, **kw):
        if mode is None:
            mode = self.mode
        energy = self.beam_modes[mode]["topEnergy"]/1e9
        myprint(print_sep(car_sep="="), **kw)
        myprint ("! RF SYSTEM (Booster V3.1) for {:3.2f} GeV beam energy".format(
            energy),lower=False,**kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint(print_sep(txt=" Definiton of variables ", car_sep="-"), 
                lower=False, **kw)        
        myprint(print_sep(car_sep="-"), **kw)

        Vtot = 0
        RFVoltage = self.beam_modes[mode]["topVoltage"]
        for volt in RFVoltage:
            Vtot += volt

        myprint(f"""switch_RF_on = 0;
	VRF  = {Vtot};
	LGRF = 0.5;""", **kw)
        for volt, cav in zip(RFVoltage, self.RF_cavities):
            freq = int(np.round(cav["freq"]/1e6))            
            ntot = cav["nb_cavities"]*cav["nb_cells"]
            if ntot == 0:
                Vcell = 0
            else:
                Vcell = volt/ntot
            myprint("""
!
! {freq} MHz system
	LRFcell{freq}         = {LRFcell};
    noRFcavities{freq}      = {noRFcavities};
	noRFcells{freq} = {noRFcells};
	VRF{freq}             := {volt};
    harmonic{freq} = {harm};
    IF (noRFcavities{freq}*noRFcells{freq} > 0) {{
        Vcell{freq}           := VRF{freq}/noRFcavities{freq}/noRFcells{freq} * switch_RF_on;       ! = {Vcell} MHz
        }} else {{
            Vcell{freq} = 0;}}
    LGRF{freq}            := cos(switch_RF_on*0.5*pi)*0.5 + sin(switch_RF_on*0.5*pi)*LGRF;   ! = 0.5, if RF switched off, and LGRF, if RF switched on
    """.format(freq=freq,
    LRFcell=cav["L_cell"],
    noRFcells= cav["nb_cells"], harm=cav["harm"],
    noRFcavities=cav["nb_cavities"], volt=volt, Vcell=Vcell), 
    **kw)

        myprint(print_sep(car_sep="-"), **kw)        
        myprint(print_sep(txt=" Element definitions ", car_sep="-"), 
                lower=False, **kw)        
        myprint(print_sep(car_sep="-"), **kw)        
        for cav in self.RF_cavities:
            f = int(np.round(cav["freq"]/1e6))
            myprint(f"CAVcell{f}  :  RFCAVITY,   L:=LRFcell{f},    VOLT:=Vcell{f},  HARMON:=harmonic{f}, LAG:=LGRF{freq}, no_cavity_totalpath=false;", 
                    **kw)
        myprint(print_sep(car_sep="="), **kw)   
       
    def writeCryoModule(self, position, label_sec=None, n_cav=0, **kw):
        cav = self.RF_cavities[n_cav]
        freq = int(np.round(cav["freq"]/1e6))
        print( position, cav)
        pos = position -cav["L_cavity"]-cav["drift_cavity"]\
            -(cav["nb_cells"]*1.5-1)*cav["L_cell"]
        delta_pos = 0.5*(cav["L_cavity"]-cav["nb_cells"]*cav["L_cell"]*1.5)+ 0.75*cav["L_cell"]
        pos = position + delta_pos
        for i in np.arange(cav["nb_cavity_module"]):
            for j in np.arange(cav["nb_cells"])*1.5:
                if label_sec is not None:
                    myprint (
                        '\tINSTALL, ELEMENT=CAVcell{f}, \tat= {pos}, \tfrom={label};'.format(
                        pos=pos+j*cav["L_cell"], f=freq,
                        label=label_sec), **kw)
                else:
                    myprint ('\tINSTALL, ELEMENT=CAVcell{f}, \tat= {pos};'.format(
                        pos=pos+j*cav["L_cell"], f=freq), **kw)                   
            pos += cav["L_cavity"]
        myprint ('', **kw)
        return cav["nb_cavity_module"]
 
    def write_sequence(self, seqname=None, nins=-1, **kw):
        if seqname is None: seqname = self.name_sections[nins]
        myprint(print_sep(car_sep="="), **kw)
        energy = self.beam_modes[self.mode]["topEnergy"]/1e9
        myprint ("!  INSTALL CAVITIES FOR {0:3.2f}  GeV BEAM ENERGY (Booster V3.1)".format(
            energy), **kw)
        myprint(print_sep(car_sep="="), **kw)
        myprint("""
                !
                use, sequence = {0};
                SEQEDIT, sequence={0};
                flatten;""".format(seqname), **kw)
        cavcount = [0 for _ in np.arange(len(self.RF_cavities))]
        for i_cav, cav in enumerate(self.RF_cavities):
            posRF = cav["pos_cav"]
            if len(posRF)>0: myprint(print_sep(car_sep="-"), **kw)
            for i_pos, lpos in enumerate(posRF):
                if nins<0 or i_pos == nins:
                    for pos in lpos:
                        cavcount[i_cav] += self.writeCryoModule(
                            pos,self.ref_pos[i_pos],n_cav=i_cav,**kw)
        myprint(print_sep(car_sep="-"), **kw)
        myprint ("""flatten;
                 ENDEDIT;
                 use, sequence = {0};""".format(seqname), **kw)
        myprint(print_sep(car_sep="="), **kw)
        
    def print_insertRF(self, modes=None):
        mode0 = self.mode
        if modes is None:
            modes = np.arange(len(self.modes))
        elif isinstance(modes, int):
            modes = [modes]
        for im in modes:
            self.set_mode(mode=im)
            with open(self.file_ele, "w") as fout:
                self.print_elements(out=fout)
            for i_sec, fsec in enumerate(self.file_seq):
                with open(fsec, "w") as fout:
                    self.write_sequence(nins=i_sec, out=fout)
        self.set_mode(mode0)

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('file_input', type=str, nargs='*',
                        help='Input files', default=None)
    for kv in HEBRf.default_values.keys():
        parser.add_argument("--"+kv)
    args = parser.parse_args()
    kw = {'file_input': args.file_input}
    for key in HEBRf.default_values.keys():
        val = getattr(args, key)
        if val is not None: kw[key] = val
    myHEBRF = HEBRf(**kw)
    myHEBRF.print_insertRF()
