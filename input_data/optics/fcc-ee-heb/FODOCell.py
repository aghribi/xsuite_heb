# -*- coding: utf-8 -*-
"""
Created on Thu Jan 14 13:32:19 2021

@author: Antoine chance
@email: antoine.chance@cea.fr
"""

import numpy as np

from sequence import Sequence
from arc_pattern import ArcPattern

class FODOHalfCell(Sequence):
    def __init__(self, ltot_sec="l_cell",
                 dl_QB="DL_MB_SSS", dl_BB="DL_MB_MB",
                 ndip=2, begin_qp = True, 
                 pattern = None,
                 quad_seq=Sequence([
                     {"type": "MSF", "l": "L_SX", "K2": "K2SF"},
                     {"type": "", "l": "DL_QQ"},
                     {"type": "MQF", "l": "L_QP", "K1": "K1QF"},
                     {"type": "", "l": "DL_QQ"},
                     {"type": "BPM", "l": "L_BPM"},
                     {"type": "", "l": "DL_QQ"},
                     {"type": "CORR", "l": "L_CORR"},
                     ], length="L_SSS"),
                 dip_seq=Sequence([
                     {"type": "MB", "l": "L_MB"}
                     ], length="L_MB"), **kw):
        assert ((pattern is None) or isinstance(pattern, ArcPattern))
        Sequence.__init__(self, **kw)
        self.pattern = pattern
        self.ltot_sec = ltot_sec
        self.begin_qp = begin_qp
        self.dl_QB = dl_QB
        self.dl_BB = dl_BB        
        if isinstance(ndip, int):
            self.ndip = ndip
            self.list_dip = np.arange(ndip)
        elif isinstance(ndip, (list, np.ndarray, tuple)):
            self.ndip = len(ndip)
            self.list_dip = np.array(ndip, dtype = int)
        else:
            raise TypeError("ndip has the wrong type")
        self.quad_seq = self.check_sequence(quad_seq)[0]
        self.dip_seq = self.check_sequence(dip_seq)
        self.set_pattern()
        self.update_sequence(**kw)
        
    def update_sequence(self, **kw):
        Sequence.__init__(self, self.make_sequence(), **kw)

    def check_sequence(self, seq):    
        if isinstance(seq, Sequence):
            return [Sequence(seq) for _ in np.arange(max(self.ndip,1))]
        elif isinstance(seq, list):
            return [Sequence(x) for x in seq]
        else:
            raise TypeError("seq has the wrong type")

    def set_pattern(self, pattern=None):
        if pattern is None: pattern = self.pattern
        if pattern is None: return
        self.quad_seq.set_pattern(pattern.pattern_qpole())
        for i_dip, dip in enumerate(self.dip_seq):
            dip.set_pattern(pattern.pattern_dipole(dip=i_dip))

    def make_sequence(self, begin_qp=None):
        if begin_qp is None: begin_qp = self.begin_qp
        seq = Sequence(length=0, name=self.name_seq)
        if begin_qp:
            seq += self.quad_seq
        seq += Sequence(list_elem=[{"l":self.dl_QB, "type":"drift"}])
        for idip in self.list_dip:
            seq += self.dip_seq[idip]
            if (idip<self.ndip-1):
                seq += Sequence(list_elem=[{"l":self.dl_BB, "type":"drift"}])
            else:
                seq += Sequence(list_elem=[{"l":self.dl_QB, "type":"drift"}])
        if not begin_qp:
            seq += self.quad_seq
        seq.set_length(self.ltot_sec)
        seq.apply_pattern()
        return seq

    def set_k1(self, k1):
        for elem in self.quad_seq.list_elem:
            if "k1" in elem.keys():
                elem["k1"] = k1
        self.update_sequence()

    def set_k2(self, k2):
        for elem in self.quad_seq.list_elem:
            if "k2" in elem.keys():
                elem["k2"] = k2
        self.update_sequence()

    def delete_sextupole(self):
        for elem in self.quad_seq.list_elem:
            if "k2" in elem.keys():
                elem["type"] = "drift"
        self.update_sequence()
        
if __name__ == "__main__":
    pattern = ArcPattern()
    seq = FODOHalfCell(name="arc_cell", pattern=pattern, ndip=0)
    seq.set_k1("k1_toto")
    seq.print_madx()    