# -*- coding: utf-8 -*-
"""
Created on Wed Feb  3 11:32:46 2021

@author: Antoine Chance
@email: antoine.chance@cea.fr
"""
import numpy as np 

from tools import myprint, print_sep

def macro_extract(name_seq="FCC_HEB", nsec=8, **kw):
    myprint(print_sep(), **kw)
    myprint("! MACRO TO EXTRACT THE DIFFERENT SUBSEQUENCES", **kw)
    myprint("EXTRACT_SEQ(): MACRO = {", **kw)
    myprint("use, sequence = {};".format(name_seq), **kw)
    myprint("seqedit, sequence = {};".format(name_seq), **kw)
    myprint("flatten;", **kw)
    myprint("cycle, start = S.DIS_RIGHT.a8;", **kw)
    myprint("flatten;", **kw)
    for i_sec in np.arange(nsec)+1:
        left="S1.DIS_RIGHT.a{}".format(np.mod(i_sec-2, 8)+1)
        mid="ip{}".format(i_sec)
        right="E1.DIS_LEFT.a{}".format(i_sec)
        name_left = "left_match_sec{}".format(i_sec)
        name_right = "right_match_sec{}".format(i_sec)
        myprint("extract, sequence={}, from={}, to={}, newname={};".format(
            name_seq, left, mid, name_left), **kw)
        myprint("extract, sequence={}, from={}, to={}, newname={};".format(
            name_seq, mid, right, name_right), **kw)
    for i_sec in np.arange(nsec)+1:
        left="S1.DIS_LEFT.a{}".format(i_sec)
        right="E.DIS_LEFT.a{}".format(i_sec)
        myprint(
            "extract, sequence={}, from={}, to={}, newname={};".format(
                name_seq, left, right, f"match_dis_{i_sec}_left"), **kw)
        left="S1.DIS_RIGHT.a{}".format(i_sec)
        right="E.DIS_RIGHT.a{}".format(i_sec)
        myprint(
            "extract, sequence={}, from={}, to={}, newname={};".format(
                name_seq, left, right, f"match_dis_{i_sec}_right"), **kw)
    myprint("endedit;", **kw)
    for i_sec in np.arange(8)+1:
        seq = "left_match_sec{}".format(i_sec)
        myprint("""use, sequence={seq};
                seqedit, sequence={seq};
                flatten;
                reflect;
                flatten;
                endedit;""".format(seq=seq), **kw)
    myprint("use, sequence = {};".format(name_seq), **kw)
    myprint("};", **kw)

def cycle_ring(**kw):
    myprint(print_sep(), **kw)
    myprint("""! MACRO TO MODIFY THE INITIAL STARTING POINT OF HEB RING
            CYCLE_HEB_RING(START_POINT) : MACRO = {
            SEQEDIT, SEQUENCE=FCC_HEB;
            FLATTEN;
            CYCLE, START=START_POINT;
            FLATTEN;
            ENDEDIT;
            USE, SEQUENCE=FCC_HEB;
            };""", **kw)
            
def tws_select(**kw):
    myprint(print_sep(), **kw)
    myprint("""! MACRO TO SELECT THE COLUMNS IN TWISS TABLE
            TWS_SELECT() : MACRO = {
            SELECT,FLAG=TWISS,CLEAR;
            SELECT,FLAG=TWISS,COLUMN=NAME,KEYWORD,S,L,X,Y,BETX,BETY,ALFX,ALFY,
            DX,DPX,DY,DPY,MUX,MUY,WX,WY,TILT,ANGLE,
            K1L,K2L,K1SL,K2SL,APERTYPE,APER_1,APER_2,APER_3,APER_4;
            };""", **kw)

def mk_tune(**kw):
    myprint(print_sep(), **kw)
    myprint("""! MACRO TO COMPUTE DETUNING WITH MOMENTUM WITH MADX
            mk_tune(ring): macro = {
            select,flag=twiss,clear;
            select,flag=twiss,column=name,betx,bety;
            select,flag=summ,clear;
            select,flag=summ,column=bx1,by1,bx2,by2,bx3,by3,bx4,by4,bx5,by5,
            bx6,by6,bx7,by7,bx8,by8;
            use,sequence=ring;twiss;
            bx10=table(twiss,IP1,betx);bx1:=(table(twiss,IP1,betx)/bx10-1.)*100.;
            by10=table(twiss,IP1,bety);by1:=(table(twiss,IP1,bety)/by10-1.)*100.;
            bx50=table(twiss,IP5,betx);bx5:=(table(twiss,IP5,betx)/bx50-1.)*100.;
            by50=table(twiss,IP5,bety);by5:=(table(twiss,IP5,bety)/by50-1.)*100.;
            bx30=table(twiss,IP3,betx);bx3:=(table(twiss,IP3,betx)/bx30-1.)*100.;
            by30=table(twiss,IP3,bety);by3:=(table(twiss,IP3,bety)/by30-1.)*100.;
            bx70=table(twiss,IP7,betx);bx7:=(table(twiss,IP7,betx)/bx70-1.)*100.;
            by70=table(twiss,IP7,bety);by7:=(table(twiss,IP7,bety)/by70-1.)*100.;
            twiss,sequence=ring, DELTAP=-0.0025:0.00251:0.0001;
            select,flag=summ,clear; 
            write,table=summ,file=summ_ring.tfs;
            };""", **kw)

def set_tune(nsec=8, **kw):
    myprint(print_sep(), **kw)
    myprint("! MACRO TO SET THE TARGET TUNES IN THE CELLS", **kw)
    myprint("set_target_tune_cell(QX_cell, QY_cell): macro = {", **kw)    
    myprint("mux_ins = QX_cell; muy_ins = QX_cell;", **kw)
    for i in np.arange(nsec)+1:
        myprint(f"mux_a{i} = QX_cell; muy_a{i} = QY_cell;", **kw)
        myprint(f"mux_dsl_a{i} = QX_cell; muy_dsl_a{i} = QY_cell;", **kw)
        myprint(f"mux_dsr_a{i} = QX_cell; muy_dsr_a{i} = QY_cell;", **kw)            
    myprint("};", **kw)
    
def print_all_misc(name_seq="FCC_HEB", nsec=8, **kw):
    macro_extract(name_seq=name_seq, nsec=8, **kw)
    cycle_ring(**kw)
    tws_select(**kw)
    mk_tune(**kw)
    set_tune(nsec=nsec, **kw)
    
if __name__ == "__main__":
    print_all_misc()