# -*- coding: utf-8 -*-
"""
Created on Wed Jan 27 17:49:26 2021

@author: Antoine Chance
@email: antoine.chance@cea.fr
"""
import numpy as np

from sequence import Sequence, Element
from HEB_arc import HEBArc

from tools import myprint, print_sep

class HEBSequence(object):
    def __init__(self, ncells_arc=[10]*8, ncells_ds=10, 
                 ncells_match_ds=3, ncells_arc_ds=3, ndip=2):
        self.ncells_arc = ncells_arc
        ncells_ds = max(np.max(ncells_ds), ncells_match_ds+ncells_arc_ds)
        self.ncells_ds = ncells_ds
        self.ncells_match_ds = ncells_match_ds
        self.ncells_arc_ds = ncells_arc_ds
        self.ncells_mid_ds = self.ncells_ds-ncells_arc_ds-ncells_match_ds
        self.ndip = ndip
        self.arcs = []
        self.length_arc = []
        self.length_dis_left = []
        self.length_dis_right = []
        for i_num, ncells in enumerate(self.ncells_arc):
            arc = HEBArc(ncells=ncells, ncells_ds=self.ncells_ds, num=i_num+1, 
                         ncells_match_ds=self.ncells_match_ds, 
                         ncells_arc_ds=self.ncells_arc_ds, 
                         ndip=self.ndip)
            self.arcs.append(arc)
            self.length_arc.append(arc.length_arc)
            self.length_dis_left.append(arc.length_dis_left)
            self.length_dis_right.append(arc.length_dis_right)
        self.n_arcs = len(self.arcs)
        
    def __make_seq(self):
        list_elem = []
        for i_sec in np.arange(self.n_arcs):
            a, b, c = self.arcs[i_sec].sequences
            list_elem.append(Element({
                "type":"INSERTION_{}".format(i_sec+1),
                "l": f"L_INSERTION_{i_sec+1}"
                }))
            list_elem.extend([Element({
                    "type":x.name_seq,
                    "l":x.length
                    }) for x in [a, b, c]]) 
        seq_tot = Sequence(list_elem)
        return seq_tot
    
    def __repr__(self):
        self.print_madx()

    def print_length(self, **kw):
        myprint(print_sep(), **kw)
        for i, l_arc, ldis_l, ldis_r in zip(
                np.arange(self.n_arcs)+1, self.length_arc, 
                self.length_dis_left, self.length_dis_right):
            myprint(f"REAL CONST L_ARC_{i} = {l_arc};", **kw)
            myprint(f"REAL CONST L_DIS_{i}_left = {ldis_l};", **kw)
            myprint(f"REAL CONST L_DIS_{i}_right = {ldis_r};", **kw)

    def print_madx(self, with_header=True, **kw):
        if with_header:
            self.print_length(**kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" DISPERSION SUPPRESSORS "), lower=False,**kw)
        for seq in self.arcs:
            seq.print_dis_left(**kw)
            seq.print_dis_right(**kw)
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" ARCS "), lower=False, **kw)
        for seq in self.arcs:
            seq.print_arc(**kw)
        myprint(print_sep(), **kw)
        # myprint(print_sep(txt=" ARC CELLS "), lower=False,**kw)
        # self.sarc_seq.get_fodo(with_marker=True).print_madx(**kw)
        # self.sarc_seq.get_fodo_dis(with_marker=True).print_madx(**kw)
        # self.larc_seq.get_fodo(with_marker=True).print_madx(**kw)
        # self.larc_seq.get_fodo_dis(with_marker=True).print_madx(**kw)
        for seq in self.arcs:
            for a in seq.sequences:
                myprint("USE, SEQUENCE={};".format(a.name_seq), **kw)
        seq_tot = self.__make_seq()
        seq_tot.print_madx(new_elem=False, **kw)
        myprint("USE, SEQUENCE={};".format(seq_tot.name_seq), **kw)
                
if __name__ == "__main__":
    heb = HEBSequence()
    heb.print_madx()