# -*- coding: utf-8 -*-
"""
Created on Fri Feb  5 16:43:16 2021

@author: Antoine Chance
@email: antoine.chance@cea.fr
"""

import sys
import numpy as np
from pathlib import Path
from fractions import Fraction

from dict_json import DictFCC
from booster_geometry import RingGeometry
from tools import myprint, print_sep, FODO_param
from HEB_sequence import HEBSequence
from HEB_insertion import HEBInsertion
from HEB_matching_macros import print_all_matching_macros
from HEB_misc import print_all_misc
from HEB_rf import HEBRf

class HEB_Ring(object):
    __default_values = DictFCC({
        "author":[
            "Antoine CHANCE, Barbara DALENA, Université Paris-Saclay, CEA",
            "Bastian Haerer, KIT"
            ],
        "email": "antoine.chance@cea.fr",
        "title": "FCC-ee Booster Version 4",
        "basename":"FCCee_heb",
        "wrk_dir":"./optics",
        "beam_modes": [
      {
         "injEnergy": 20e9,
		 "name": "Z",
         "nbunch": 16640,
         "npart":  1.7e11,
         "topEnergy": 45.6e9,
         "topVoltage": [140.0, 0],
		 "mux": 0.16666667, "muy": 0.16666667,
		 "mux_tot": 278.225 , "muy_tot": 277.29
      },
      {
         "injEnergy": 20e9,
 		 "name": "W",
         "nbunch": 2000,
         "npart":  1.5e11,
         "topEnergy": 80e9,
         "topVoltage": [750.0, 0],
		 "mux": 0.16666667, "muy": 0.16666667,
		 "mux_tot": 278.225 , "muy_tot": 277.29
      },
      {
         "injEnergy": 20e9,
 		 "name": "H",
         "nbunch": 393,
         "npart": 1.5e11,
         "topEnergy": 120e9,
         "topVoltage": [2000.0, 0],
		 "mux": 0.25, "muy": 0.25,
		 "mux_tot": 415.225, "muy_tot": 416.29
      },
      {
         "injEnergy": 20e9,
 		 "name": "tt",
         "nbunch": 48,
         "npart": 2.3e11,
         "topEnergy": 182.5e9,
         "topVoltage": [2000.0, 8930.0],
		 "mux": 0.25, "muy": 0.25,
		 "mux_tot": 415.225, "muy_tot": 416.29
      }
   ],
        "betxmax_sec": [110, 110, 200, 110, 110, 110, 200, 110],
        "betymax_sec": [110, 110, 200, 110, 110, 110, 200, 110],
        "betxmax_dis": [110, 110, 200, 110, 110, 110, 200, 110],
        "betymax_dis": [110, 110, 200, 110, 110, 110, 200, 110],
        "dxmax_dis": [0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4],
        "dxmin_dis": [-0.1, -0.1, -0.1, -0.1, -0.1, -0.1, -0.1, -0.1],
        "beam_mode": 0,
        "insertion_seq":None,
        "insertion_str":None,
        "file_str":None,
        "file_ele":None,
        "pattern_simp":"FCCee_heb_ref",
        "length_cell_sec": [50., 50, 100, 50 , 50, 50, 100, 50],
        "length_cell_ms_sec": [None, None, 75, None, None, None, 75, None],
        "ncells_ms": 1,
        "file_aperture":None,
        "file_macros":None,
        "length_SSS":2.5,
        "length_SSS2":2.0,
        "ds_QS": 0.15,
        "qx_tot": 295.27,
        "qy_tot": 294.35,
        "dqx": 0,
        "dqy": 0,
        "fam_BPM":{
            "BPM":{"length":0.,"aperture":50,"desc":"main BPM","Imax":1}
            },
        "fam_corr":{
            "corr":{"length":0.,"aperture":50,"desc":"main dipole corrector",
                    "Imax":1}
            },
        "fam_dipole":{
            "MB":{"length":11.1,"max":1,"aperture":50,
                  "desc":"main arc dipole","Imax":1},
            "MBDS":{"length":11.1,"max":1,"aperture":50,
                    "desc":"main DIS dipole","Imax":1}
            },
        "fam_Qpole":{
            "MQ":{"length":1.5,"max":360,"aperture":50,
                  "desc":"main quadrupole","Imax":1}
            },
        "fam_sextupole":{
            "MS":{"length":0.5,"max":7000,"aperture":50,
                  "desc":"main sextupole","Imax":1}
            },
        "fam_octupole":{},
        "fam_multipole":{},
        "centre":False,
        "tolerance":1e-16,
        "ncells_ds": 10,
        "ncells_match_ds": 4,
        "ncells_arc_ds": 3,
        "ndip_cell": 2,
        "ndip_cell_ds": 2,
        "round_tune":1,
        "geometry":None,
        "para_RF": None,
        "sec_tune" : [3,7],
        "sec_RF" : [6,8],
        "n_arcs": 8
    })
    def __init__(self, input_file=None, **kw):
        self.kw_loc = DictFCC(HEB_Ring.__default_values)
        if input_file is not None:
            self.kw_loc.load(input_file)
            #self.kw_loc.update(self.dict_data)
        self.kw_loc.update(kw)
        for key, value in self.kw_loc.items():
            setattr(self, key, value)
        if self.insertion_seq is None:
            self.insertion_seq = 8*[None]
        if self.insertion_str is None:
            self.insertion_str = 8*[None]
        if self.file_macros is None:
            self.file_macros = []
        if self.file_ele is None:
            self.file_ele = []
        if self.wrk_dir is None:
            self.wrk_dir = Path.cwd()
        else:
            self.wrk_dir = Path(self.wrk_dir)
            if self.wrk_dir.exists():
                if not self.wrk_dir.is_dir():
                    raise FileExistsError("{} is not a directory".format(
                        self.wrk_dir))
            else:
                self.wrk_dir.mkdir(parents=True)
        self.mux = self.beam_modes[self.beam_mode]["mux"]
        self.muy = self.beam_modes[self.beam_mode]["muy"]
        self.stdout = sys.stdout
        self.init_geom()
        self.init_strength()
        self.sequence =  HEBSequence(
            ncells_arc=self.ncells_arc, 
            ncells_ds=self.ncells_ds, ncells_match_ds=self.ncells_match_ds, 
            ncells_arc_ds=self.ncells_arc_ds, ndip=self.ndip_cell)
        name_mode = self.beam_modes[self.beam_mode]["name"]
        if ((self.file_str is None) or (self.file_str == [])):
            fstr =  f"{self.basename}_mode{name_mode}.str"
            with open(self.wrk_dir / fstr, "w") as fin:
                self.print_init_strength(out=fin)
            self.file_str = [fstr]
        self.init_insertions()
        self.hebrf = HEBRf(file_input = self.para_RF, 
                      beam_modes=self.beam_modes,
                      circumference=self.geometry.tot_length,
                      length_sss = self.length_SSS, 
                      length_sss2 = self.length_SSS2, 
                      length_insertion = [self.geometry.l_sec[i_seq-1] for i_seq in self.sec_RF],
                      l_cell_ms = [self.length_cell_ms_sec[i_seq-1] for i_seq in self.sec_RF],
                      l_cell = [self.length_cell_sec[i_seq-1] for i_seq in self.sec_RF],
                      ncell_ms = [self.ncells_ms for i_seq in self.sec_RF],
                      wrk_dir = self.wrk_dir, mode=self.beam_mode)
        self.hebrf.print_insertRF(modes=self.beam_mode)
        self.file_ele.append(self.hebrf.file_ele.name)
        self.file_seq.extend([s.name for s in self.hebrf.file_seq])
        fele =  (self.basename + ".ele")
        with open(self.wrk_dir / fele, "w") as fin:
            self.print_elements(out=fin)
        self.file_ele.append(fele)
        fseq = (self.basename + ".seq")
        with open(self.wrk_dir / fseq, "w") as fin:
            self.sequence.print_madx(out=fin)
        self.file_seq.append(fseq)
        fmacro = (self.basename + "_misc_macros.madx")
        with open(self.wrk_dir / fmacro, "w") as fin:        
            print_all_misc(name_seq="FCC_HEB", out=fin)
            self.print_init_beam(out=fin)
            myprint(print_sep(), out=fin)
        self.file_macros.append(fmacro)
        fmacro = (self.basename + "_matching_macros.madx")
        with open(self.wrk_dir / fmacro, "w") as fin:
            print_all_matching_macros(
                list_ip=self.list_ip,
                sec_tune=self.sec_tune,
                nknobs_sec=2*self.ncells_ms, nknobs_ds=2*self.ncells_match_ds, 
                nknobs_arc=2*self.ncells_arc_ds, out=fin)
        self.file_macros.append(fmacro)
        fmacro =  f"{self.basename}_mode{name_mode}_save_macros.madx"
        with open(self.wrk_dir / fmacro, "w") as fin:
            self.print_save_strength(out=fin)
            myprint(print_sep(), out=fin)
        self.file_macros.append(fmacro)
        fmadx = f"{self.basename}_mode{name_mode}.madx"
        with open(self.wrk_dir / fmadx, "w") as fin:
            self.print_main_file(out=fin)
        fmadx = f"{self.pattern_simp}_mode{name_mode}.madx"
        with open(self.wrk_dir / fmadx, "w") as fin:
            self.print_simp_file(out=fin)       
        
        
    def print_init_beam(self, **kw):
        myprint(print_sep(), **kw)
        myprint("load_beam(): macro = {", **kw)
        for i_beam, dict_beam in enumerate(self.beam_modes):
            myprint("""if (beam_mode == {mode}) {{
                pbeam_inj := {inj_energy};
                pbeam_top := {top_energy};                    
                Ebeam_inj := sqrt( pbeam_inj^2 + emass^2 );
                Ebeam_top := sqrt( pbeam_top^2 + emass^2 );
                Nbun := {nbun}; Npar := {npar:e}; 
                }};""".format(
                    mode=i_beam, 
                    inj_energy=dict_beam["injEnergy"]*1e-9,
                    top_energy=dict_beam["topEnergy"]*1e-9,
                    nbun = dict_beam["nbunch"], 
                    npar = dict_beam["npart"]), **kw)
        myprint("""if (injection_mode == 1) {
            Ebeam := Ebeam_inj;
            } else {
                Ebeam := Ebeam_top;
                };""", **kw)
        myprint("""if (with_radiate == 0) {
                beam, particle = electron, 
                npart = Npar, 
                kbunch = Nbun, 
                energy = Ebeam, 
                radiate = false;            
                } else {
                beam, particle = electron, 
                npart = Npar, 
                kbunch = Nbun, 
                energy = Ebeam, 
                radiate = true;            
                };""", **kw)
        myprint("};", **kw)
        
    def init_insertions(self):
        file_seq = []
        self.list_ip = []
        lqp = self.fam_Qpole["MQ"]["length"]
        lqp = self.length_SSS2
        new_file_str =[]
        self.ncells_sec = []
        for i_seq, file_in in enumerate(self.insertion_seq):
            if self.length_cell_ms_sec[i_seq] < 0:
                self.length_cell_ms_sec[i_seq] = None
            if file_in is None:
                self.list_ip.append(i_seq+1)
                fseq = "{}_sec{}.seq".format(self.basename, i_seq+1)
                fstr = "{}_sec{}.str".format(self.basename, i_seq+1)
                l_sec = self.geometry.l_sec[i_seq]
                sec = HEBInsertion(
                    l_sec-self.length_SSS, lqp, num=i_seq+1, 
                    l_cells=self.length_cell_sec[i_seq], 
                    l_cells_ms=self.length_cell_ms_sec[i_seq], 
                    n_cells_ms=self.ncells_ms, 
                    mux=self.mux, muy=self.muy, 
                    name=f"INSERTION_{i_seq+1}", 
                    length=f"L_INSERTION_{i_seq+1}")
                self.ncells_sec.append(sec.n_cells)
                self.length_cell_ms_sec[i_seq] = sec.l_cells_ms
                self.length_cell_sec[i_seq] = sec.l_cells
                with open(self.wrk_dir / fseq, "w") as fin:
                    sec.print_seq_file(out=fin)
                with open(self.wrk_dir / fstr, "w") as fin:
                    sec.print_strength_file(out=fin)
                new_file_str.append(fstr)
                file_seq.append(fseq)
            else:
                file_seq.append(file_in)
                fstr = self.insertion_str[i_seq]
                if fstr is not None: self.file_str.append(fstr)                    
        self.file_str = new_file_str + self.file_str
        self.file_seq = file_seq
            
    def init_geom(self):
        keywords = ["l1_arc", "l1_ds_left", "l1_ds_right"]

        kw = dict()
        kw["l_dipole"] = self.fam_dipole["MB"]["length"]
        for key in RingGeometry.default_values:
            if hasattr(self, key):
                kw[key] = getattr(self, key)
        self.geometry = RingGeometry(self.geometry, **kw)
        self.ndip_cell = self.geometry.ndip
        self.ndip_cell_ds = self.geometry.ndip
        self.ncells_arc = self.geometry.ncells_arc
        self.ncells_ds = self.geometry.ncells_ds[0]
        self.ds_BB = self.geometry.ds_dipoles
        for key in keywords:
            setattr(self, key, getattr(self.geometry, key))

        self.ds_BQ_arc = self.l1_arc-self.length_SSS*0.5
        self.ds_BQ_dis_left = self.l1_ds_left-self.length_SSS*0.5
        self.ds_BQ_dis_right = self.l1_ds_right-self.length_SSS*0.5
        self.l_cell_arc = self.geometry.lc_arc
        self.l_cell_ds_left = self.geometry.lc_ds_left
        self.l_cell_ds_right = self.geometry.lc_ds_right
        self.theta_dipole = -self.geometry.th_dipole
        self.n_arc = len(self.ncells_arc)

    def init_strength(self):
        self.fodo_arc = [
            FODO_param(lc, ang_tot=2*self.ndip_cell*th, mux=self.mux, muy=self.muy) \
                for lc, th in zip(self.l_cell_arc, self.theta_dipole)]
        self.fodo_ds_left = [
            FODO_param(lc, ang_tot=2*self.ndip_cell*th, mux=self.mux, muy=self.muy) \
                for lc, th in zip(self.l_cell_ds_left, self.theta_dipole)]
        self.fodo_ds_right = [
            FODO_param(lc, ang_tot=2*self.ndip_cell*th, mux=self.mux, muy=self.muy) \
                for lc, th in zip(self.l_cell_ds_right, self.theta_dipole)]

    def print_elements(self, **kw):
        def print_length_section():
            desc = "section housing qpoles and correctors"            
            myprint(
            "real const l_SSS = {}; ! length of the {} [m]".format(
                self.length_SSS, desc), **kw)
            myprint(
            "real const l_SSS2 = {}; ! length of the {} [m]".format(
                self.length_SSS2, desc), **kw)
            myprint("real const LENGTH_COLL = {}; ! TOTAL COLLIDER LENGTH".format(
                self.geometry.tot_length), **kw)
            for i, lsec in enumerate(self.geometry.l_sec):                
                myprint(f"real const L_INSERTION_{i+1} = {lsec}-L_SSS; ! TOTAL LENGTH OF INSERTIOn {i+1}", **kw)
            for i, nc in enumerate(self.ncells_sec):                
                myprint(f"int const NFODO_INSERTION_{i+1} = {nc:d}; ! number of fodo cells in insertion {i+1}", **kw)
            for i, nc in enumerate(self.ncells_arc):
                myprint(f"int const NFODO_ARC_{i+1} = {nc:d}; ! number of fodo cells in arc {i+1}", **kw)
            for i, lc, lc_left, lc_right in zip(
                    np.arange(self.n_arc),self.l_cell_arc, 
                    self.l_cell_ds_left, 
                    self.l_cell_ds_right):
                myprint(
                    f"real const l_cell_arc_{i+1} = {lc}; ! length of the cell in the arc {i+1} [m]", **kw)
                myprint(
                    f"real const l_cell_ds_{i+1}_left = {lc_left}; ! length of the cell in the left DIS of the arc {i+1} [m]", **kw)
                myprint(
                    f"real const l_cell_ds_{i+1}_right = {lc_right}; ! length of the cell in the right DIS of the arc {i+1} [m]", **kw)
        def print_length_element():
            for type_fam in ["fam_dipole", "fam_Qpole", "fam_sextupole", 
                             "fam_octupole", "fam_multipole", "fam_BPM", 
                             "fam_corr"]:
                fam = getattr(self, type_fam)
                for key, value in fam.items():
                    if "desc" in value.keys():
                        myprint(
                            "real const l_{} = {}; ! length of the {} [m]".format(
                            key, value["length"], value["desc"]), **kw)
                    else:
                        myprint(
                            "real const l_{} = {};".format(key, value["length"]), 
                            **kw)
        def print_distance():
            myprint(
                "real const dl_MB_MB = {}; ! distance between 2 dipoles [m]".format(
                self.ds_BB), **kw)
            myprint(
                "real const dl_QQ = {}; ! distance between 2 elements in the quadrupole section [m]".format(
                self.ds_QS), **kw)
            for i, ds_bq, ds_bq_l, ds_bq_r in zip(
                    np.arange(self.n_arc), self.ds_BQ_arc, 
                    self.ds_BQ_dis_left, self.ds_BQ_dis_right):
                myprint(
                    f"real const dl_BQ_arc_{i+1} = {ds_bq}; ! distance between dipole and the QP section (arc {i+1}) [m]", **kw)
                myprint(
                    f"real const dl_BQ_ds_{i+1}_left = {ds_bq_l}; ! distance between dipole and the QP section (left DIS arc {i+1}) [m]", **kw)
                myprint(
                    f"real const dl_BQ_ds_{i+1}_right = {ds_bq_r}; ! distance between dipole and the QP section (right DIS arc {i+1}) [m]", **kw)
        def print_angle():
            for i, th in enumerate(self.theta_dipole):
                myprint(
                    f"real const th_mb_{i+1} = {th}; ! angle of MB (arc {i+1}) [rad]", **kw)
                myprint(
                    f"real const th_mb_ds_{i+1}_left = {th}; ! angle of MB (left DIS arc {i+1}) [rad]", **kw)
                myprint(
                    f"real const th_mb_ds_{i+1}_right = {th}; ! angle of MB (right DIS arc {i+1}) [rad]", **kw)
        def print_families():
            for type_fam, name_fam in zip(
                    ["fam_dipole", "fam_Qpole", "fam_sextupole", 
                     "fam_octupole", "fam_multipole", "fam_BPM", "fam_corr"],
                    ["rbend", "quadrupole", "sextupole", 
                     "octupole", "multipole", "monitor", 
                     "kicker"]):
                fam = getattr(self, type_fam)
                for key, value in fam.items():
                    myprint(
                        "{0}: {1}, l:=l_{0};".format(key, name_fam), 
                        **kw)           
        myprint(print_sep(), **kw)
        myprint(print_sep(txt = " Geometry "), **kw)
        myprint(print_sep(), **kw)
        print_length_section()
        myprint("", **kw)
        myprint(print_sep(), **kw)
        print_length_element()
        print_distance()
        myprint("", **kw)
        print_angle()
        myprint(print_sep(), **kw)
        myprint(print_sep(txt = " Elements "), **kw)
        myprint(print_sep(), **kw)
        print_families()

    def print_init_strength(self, **kw):
        lqp = self.fam_Qpole["MQ"]["length"]
        myprint(print_sep(), **kw)
        myprint(print_sep(txt = " Quadrupole "), **kw)
        myprint(print_sep(), **kw)
        for i, f_arc, f_ds_left, f_ds_right in zip(
                np.arange(self.n_arcs), self.fodo_arc, 
                self.fodo_ds_left, self.fodo_ds_right):
            kf, kd = 1./f_arc["f1"]/lqp, -1./f_arc["f2"]/lqp 
            kf_l, kd_l = 1./f_ds_left["f1"]/lqp, -1./f_ds_left["f2"]/lqp
            kf_r, kd_r = 1./f_ds_right["f1"]/lqp, -1./f_ds_right["f2"]/lqp 
            myprint(f"k1f.a{i+1} = {kf};", **kw)
            myprint(f"k1d.a{i+1} = {kd};", **kw)
            myprint(f"k1fdsl.a{i+1} = {kf_l};", **kw)
            myprint(f"k1ddsl.a{i+1} = {kd_l};", **kw)
            myprint(f"k1fdsr.a{i+1} = {kf_r};", **kw)
            myprint(f"k1ddsr.a{i+1} = {kd_r};", **kw)
            for i_m in np.arange(self.ncells_match_ds):
                myprint(f"k1dsl.a{i+1}.{2*i_m+1} := k1ddsl.a{i+1};" , **kw)
                myprint(f"k1dsl.a{i+1}.{2*i_m+2} := k1fdsl.a{i+1};" , **kw)
            for i_m in np.arange(self.ncells_match_ds):
                myprint(f"k1dsr.a{i+1}.{2*i_m+1} := k1ddsr.a{i+1};" , **kw)
                myprint(f"k1dsr.a{i+1}.{2*i_m+2} := k1fdsr.a{i+1};" , **kw)
            for i_m in np.arange(self.ncells_arc_ds):
                ii = 2*self.ncells_match_ds+2*i_m+1
                myprint(f"k1dsl.a{i+1}.{ii} := k1ddsl.a{i+1};", **kw)
                ii = 2*self.ncells_match_ds+2*i_m+2
                myprint(f"k1dsl.a{i+1}.{ii} := k1fdsl.a{i+1};", **kw)
            for i_m in np.arange(self.ncells_arc_ds):
                ii = 2*self.ncells_match_ds+2*i_m+1
                myprint(f"k1dsr.a{i+1}.{ii} := k1ddsr.a{i+1};", **kw)
                ii = 2*self.ncells_match_ds+2*i_m+2
                myprint(f"k1dsr.a{i+1}.{ii} := k1fdsr.a{i+1};", **kw)                
        myprint(print_sep(), **kw)
        myprint(print_sep(txt = " Sextupoles "), **kw)
        myprint(print_sep(), **kw)
        myprint("k2sf = 0;", **kw)
        myprint("k2sd = 0;", **kw)
        nsx_pi = Fraction(self.mux).limit_denominator(20).denominator
        per =  2*(nsx_pi+1)
        for i_num, nc in enumerate(self.ncells_arc):
            i0 = 2*self.ncells_ds + 1
            n1 = 2*nc//per
            for n in np.arange(n1):
                myprint("k2d.a{}.{:03d} := k2sd ;".format((i_num+1), i0), **kw)
                myprint("k2d.a{}.{:03d} := k2sd ;".format(i_num+1, i0+nsx_pi), **kw)
                myprint("k2f.a{}.{:03d} := k2sf ;".format(i_num+1, i0+nsx_pi+1), **kw)
                myprint("k2f.a{}.{:03d} := k2sf ;".format(i_num+1, i0+per-1), **kw)       
                i0 += per
        
        for key in ["betxmax_sec", "betymax_sec", "betxmax_dis", "betymax_dis",
                    "dxmax_dis", "dxmin_dis"]:
            list_val = getattr(self, key)
            for i_num, val in enumerate(list_val):
                myprint("{}{} = {};".format(key, i_num+1, val), **kw)

    def print_save_strength(self, **kw):
        myprint("save_strength(file1) : macro = {", **kw)
        myprint("OPTION,echo;", **kw)
        myprint("assign,echo=file1, truncate;", **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt = " Quadrupole "), **kw)
        myprint(print_sep(), **kw)
        for i in np.arange(self.n_arcs)+1:
            myprint(f"value, k1f.a{i};", **kw)
            myprint(f"value, k1d.a{i};", **kw)
            myprint(f"value, k1fdsl.a{i};", **kw)
            myprint(f"value, k1ddsl.a{i};", **kw)
            myprint(f"value, k1fdsr.a{i};", **kw)
            myprint(f"value, k1ddsr.a{i};", **kw)
            for i_m in np.arange(self.ncells_match_ds):
                myprint(f"value, k1dsl.a{i}.{2*i_m+1};" , **kw)
                myprint(f"value, k1dsl.a{i}.{2*i_m+2};" , **kw)
            for i_m in np.arange(self.ncells_match_ds):
                myprint(f"value, k1dsr.a{i}.{2*i_m+1};" , **kw)
                myprint(f"value, k1dsr.a{i}.{2*i_m+2};" , **kw)
            for i_m in np.arange(self.ncells_arc_ds):
                ii = 2*self.ncells_match_ds+2*i_m+1
                myprint(f"value, k1dsl.a{i}.{ii};", **kw)
                ii = 2*self.ncells_match_ds+2*i_m+2
                myprint(f"value, k1dsl.a{i}.{ii};", **kw)
            for i_m in np.arange(self.ncells_arc_ds):
                ii = 2*self.ncells_match_ds+2*i_m+1
                myprint(f"value, k1dsr.a{i}.{ii};", **kw)
                ii = 2*self.ncells_match_ds+2*i_m+2
                myprint(f"value, k1dsr.a{i}.{ii};", **kw)
        for i_sec in np.arange(self.n_arcs)+1:
            for i_m in np.arange(2*self.ncells_ms)+1:
                myprint("value, k1.s{}.l{};".format(i_sec, i_m), **kw)
            for i_m in np.arange(2*self.ncells_ms)+1:
                myprint("value, k1.s{}.r{};".format(i_sec, i_m), **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt = " Sextupole "), **kw)
        myprint(print_sep(), **kw)
        myprint("value, k2sf;", **kw)
        myprint("value, k2sd;", **kw)
        # The following part set the non-interleaved scheme of sextupole for 
        # 2 sextupole families only - eventually to be changed
        nsx_pi = Fraction(self.mux).limit_denominator(20).denominator
        per =  2*(nsx_pi+1)   
        for i_num, nc in enumerate(self.ncells_arc):
            i0 = 2*self.ncells_ds + 1
            n1 = 2*nc//per
            for n in np.arange(n1):
                # here we need to find a way to check if the first sextupole
                # is of family F or D
                myprint("k2d.a{}.{:03d} := k2sd ;".format((i_num+1), i0), 
                        addprint=True, **kw)
                myprint("k2d.a{}.{:03d} := k2sd ;".format(i_num+1, i0+nsx_pi),
                        addprint=True, **kw)
                myprint("k2f.a{}.{:03d} := k2sf ;".format(i_num+1, i0+nsx_pi+1),
                        addprint=True, **kw)
                myprint("k2f.a{}.{:03d} := k2sf ;".format(i_num+1, i0+per-1),
                        addprint=True, **kw)
                i0 += per
               
        for key in ["betxmax_sec", "betymax_sec", "betxmax_dis", "betymax_dis",
                    "dxmax_dis", "dxmin_dis"]:
            for i_num in np.arange(self.n_arcs):
                myprint("value, {}{};".format(key, i_num+1), **kw)
        for i_num in np.arange(self.n_arcs):
            myprint("value, "+",".join(
                ["tw_ip{}->{}".format(i_num+1, key) for key in [
                    "betx", "bety", "alfx", "alfy", "dx", "dpx"]])+";" ,**kw)
        myprint("assign,echo=terminal;", **kw)
        myprint("};", **kw)

    def print_main_file(self, **kw):
        mode = int(self.beam_mode)
        name_mode = self.beam_modes[self.beam_mode]["name"]
        myprint(print_sep(), **kw)
        myprint('title, "{}";'.format(self.title), **kw)
        myprint(print_sep(), **kw)
        if isinstance(self.author, str):
            myprint('! author, {};'.format(self.author), **kw)
        else:
            for aut in self.author:
                myprint('! author, {};'.format(aut), **kw)            
        myprint(print_sep(), **kw)
        myprint('! email, {};'.format(self.email), **kw)
        myprint(print_sep(), **kw)
        myprint("""SET, FORMAT="12D", "20.12G", "-18S";
                OPTION, RBARC=FALSE, WARN,-INFO,-ECHO;
                """, **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Macro definitions "), lower=False, **kw)
        myprint(print_sep(), **kw)
        for fmacro in self.file_macros:
            myprint('call, file = "{}";'.format(fmacro), lower=False, **kw)
        myprint(print_sep(), **kw)
        myprint(f"beam_mode = {mode};", **kw)
        myprint("injection_mode = 0;", **kw)
        myprint("with_radiate = 0;", **kw)        
        myprint("exec, load_beam();", **kw)
        myprint("exec, tws_select();", **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Element definitions "), lower=False, **kw)
        myprint(print_sep(), **kw)
        for fele in self.file_ele:
            myprint('call, file = "{}";'.format(fele), lower=False, **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Sequence definitions "), lower=False, **kw)
        myprint(print_sep(), **kw)
        for fseq in self.file_seq:
            myprint('call, file = "{}";'.format(fseq), lower=False, **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Strength definitions "), lower=False, **kw)
        myprint(print_sep(), **kw)
        for fstr in self.file_str:
            myprint('call, file = "{}";'.format(fstr), lower=False, **kw)
        myprint("exec, extract_seq();", **kw)
        myprint("tol_tar = {};".format(self.tolerance), **kw)
        mux = self.beam_modes[mode]["mux"]
        muy = self.beam_modes[mode]["muy"]
        qx_tot = self.beam_modes[mode]["mux_tot"]
        qy_tot = self.beam_modes[mode]["muy_tot"]
        myprint(f"qx_cell = {mux}; qy_cell = {muy};", **kw)
        myprint("exec, set_target_tune_cell(QX_cell, QY_cell);", **kw)
        myprint("round_tune = {};".format(self.round_tune), **kw)
        myprint("qx_tar = {};".format(qx_tot), **kw)
        myprint("qy_tar = {};".format(qy_tot), **kw)
        myprint("dqx_tar = {};".format(self.dqx), **kw)
        myprint("dqy_tar = {};".format(self.dqy), **kw)
        myprint("thin = 0;", **kw)
        myprint("exec, MATCH_linear_HEB_RING();", **kw)
        myprint("exec, match_tune_sec();", **kw)
        myprint("exec, match_chrom(DQX_TAR, DQY_TAR);", **kw)
        fstr = f"{self.basename}_mode{name_mode}.str"
        myprint('exec, save_strength("{}");'.format(fstr), lower=False, **kw)
        myprint('use, sequence = fcc_heb;', **kw)
        ftfs = f"{self.basename}_mode{name_mode}.tfs"
        myprint('twiss, file = "{}";'.format(ftfs), lower=False, **kw)
        fseq = f"{self.basename}_mode{name_mode}_gen.seq"
        myprint('save, sequence = fcc_heb, file = "{}";'.format(fseq), lower=False, **kw)

    def print_simp_file(self, **kw):
        mode = int(self.beam_mode)
        name_mode = self.beam_modes[self.beam_mode]["name"]
        myprint(print_sep(), **kw)
        myprint('title, "{}";'.format(self.title), **kw)
        myprint(print_sep(), **kw)
        if isinstance(self.author, str):
            myprint('! author, {};'.format(self.author), **kw)
        else:
            for aut in self.author:
                myprint('! author, {};'.format(aut), **kw)            
        myprint(print_sep(), **kw)
        myprint('! email, {};'.format(self.email), **kw)
        myprint(print_sep(), **kw)
        myprint("""SET, FORMAT="12D", "20.12G", "-18S";
                OPTION, RBARC=FALSE, WARN,-INFO,-ECHO;
                """, **kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Sequence definition "), lower=False, **kw)
        myprint(print_sep(), **kw)
        myprint('call, file = "{}_mode{}.ele";'.format(self.pattern_simp, name_mode), lower=False, **kw)
        myprint('call, file = "{}_mode{}.seq";'.format(self.pattern_simp, name_mode), lower=False, **kw)
        myprint('call, file = "{}_mode{}.str";'.format(self.pattern_simp, name_mode), lower=False, **kw)

        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Macro definitions "), lower=False, **kw)
        myprint(print_sep(), **kw)
        myprint('call, file = "{}_misc_macros.madx";'.format(self.basename), 
                lower=False, **kw)
        myprint(print_sep(), **kw)
        myprint(f"beam_mode = {mode};", **kw)
        myprint("injection_mode = 0;", **kw)
        myprint("with_radiate = 0;", **kw)        
        myprint("exec, load_beam();", **kw)
        myprint("exec, tws_select();", **kw)
        myprint(print_sep(), **kw)
        myprint('use, sequence = fcc_heb;', **kw)
        ftfs = f"{self.pattern_simp}_mode{name_mode}.tfs"
        myprint('twiss, file = "{}";'.format(ftfs), lower=False, **kw)
                
if __name__ == "__main__":
#    heb = HEB_Ring()
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('input_file', nargs='?', type=str, default=None,
                        help="the input file")
    parser.add_argument("-t", "--title", help="file title", type=str)
    parser.add_argument("-b", "--basename", help="sequence basename", type=str)
    parser.add_argument("-g", '--geometry_file', type=str, help="the geometry file")
    parser.add_argument('--RF_file', type=str, help="the RF parameter file")
    parser.add_argument("-w", "--wrk_dir", help="work directory", type=str)
    parser.add_argument("-p", "--pattern_simp", help="basename for a simplifeid Mad-X file", type=str)
    parser.add_argument("-m", "--beam_mode", type=int, choices=[0,1,2,3], help="Beam mode operation 0: Z, 1: W, 2: H, 3: ttbar")
    parser.add_argument("-tol", "--tolerance", type=float, help="Tolerance for matching macros")
    parser.add_argument('--round', type=int, choices=[0,1], help="0: integer part of target tune is taken into account 1: only the fractional part is considered")
    parser.add_argument('--sec_tune', type=int, nargs="*", help="number of the used insertions for tuning")
    parser.add_argument('--sec_RF', type=int, nargs="*", help="number of the used insertions to host RF cavities")
    parser.add_argument("--ds_QS", type=float, help="Distance between the quadrupole and the sextupole")
    parser.add_argument("--length_SSS", type=float, help="Length of the quadrupole block in the arcs")
    parser.add_argument("--length_SSS2", type=float, help="Length of the quadrupole block in the insertions")
    parser.add_argument("--length_cell_sec", type=str, nargs=8, help="Length of the FODO cells of the insertions")
    parser.add_argument("--length_cell_ms_sec", type=str, nargs=8, help="Length of the matching cells of the insertions")
    parser.add_argument("--ncells_ms", type=int, help="Number of matching cells in the insertions")
    parser.add_argument("--betxmax_sec", type=float, nargs=8, help="Maximum horizontal betatron functions in the insertion")
    parser.add_argument("--betymax_sec", type=float, nargs=8, help="Maximum vertical betatron functions in the insertion")
    parser.add_argument("--betxmax_dis", type=float, nargs=8, help="Maximum horizontal betatron functions in the arcs")
    parser.add_argument("--betymax_dis", type=float, nargs=8, help="Maximum vertical betatron functions in the arcs")
    parser.add_argument("--dxmax_dis", type=float, nargs=8, help="Maximum dispersion function in the arcs")
    parser.add_argument("--dxmin_dis", type=float, nargs=8, help="Minimum dispersion function in the arcs")
    parser.add_argument("--insertion_seq", type=str, nargs=8, help="Insertion sequence files")
    parser.add_argument("--insertion_str", type=str, nargs=8, help="Insertion strength files")
    parser.add_argument("--file_seq", type=str, nargs="*", help="Additional sequence files")
    parser.add_argument("--file_str", type=str, nargs="*", help="Additional strength files")
    parser.add_argument("--file_ele", type=str, nargs="*", help="Additional element files")
    parser.add_argument("--file_aperture", type=str, nargs="*", help="Additional aperture files")
    parser.add_argument("--file_macros", type=str, nargs="*", help="Additional macro files")
    parser.add_argument("--ncells_ds", type=int, help="number of cells in the dispersion suppressor")
    parser.add_argument("--ncells_match_ds", type=int, help="number of matching cells in the dispersion suppressor")
    parser.add_argument("--ncells_arc_ds", type=int, help="number of regular cells in the dispersion suppressor")
    parser.add_argument("--ndip_cell", type=int, help="number of dipoles per half-cell in the arcs")
    parser.add_argument("--ndip_cell_ds", type=int, help="number of dipoles per half-cell in the dispersion suppressor")
       
    args = parser.parse_args()
    kw = dict()
    for key, val in vars(args).items():
        if val is not None: kw[key] = val    
    # heb = HEB_Ring(beam_mode=1, **kw)
    heb = HEB_Ring(beam_mode=2, **kw)
    heb = HEB_Ring(beam_mode=3, **kw)

