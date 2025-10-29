# -*- coding: utf-8 -*-
"""
Created on Wed Jan 27 12:21:14 2021

@author: Achance
"""

import numpy as np

from sequence import Sequence, Element
from FODOCell import FODOHalfCell
from arc_pattern import ArcPattern

class FODOLattice(Sequence):
    def __init__(self, fodo_halfcell1, fodo_halfcell2, 
                 ncells=1, sec0=None, arc0=None, 
                 pattern=None, begin_qp=True,**kw):
        assert isinstance(fodo_halfcell1, FODOHalfCell)
        assert isinstance(fodo_halfcell2, FODOHalfCell)
        assert ((pattern is None) or isinstance(pattern, ArcPattern))
        self.fodo_halfcell1 = fodo_halfcell1
        self.fodo_halfcell2 = fodo_halfcell2
        self.ncells = ncells
        self.pattern = pattern
        if pattern is not None:
            if sec0 is not None: self.pattern.set_sec(sec0)
            if arc0 is not None: self.pattern.set_arc(arc0)
        Sequence.__init__(self, self.make_sequence(begin_qp=begin_qp), **kw)
#        self.make()
        
    def make_sequence(self, begin_qp=True):
        seq = Sequence()
        if self.pattern is not None:
            next_sec = self.pattern.next_sec
        else:
            next_sec = lambda : None
        for i in np.arange(self.ncells):
            seq += self.fodo_halfcell1.make_sequence(begin_qp=begin_qp)
            next_sec()
            seq += self.fodo_halfcell2.make_sequence(begin_qp=begin_qp)
            next_sec()
        return seq
    
class FODOArc(Sequence):
    def __init__(self, 
                 fodo_halfcell1, fodo_halfcell2, 
                 dsfodo_halfcell1, dsfodo_halfcell2, 
                 ncells=1, ncells_ds=1, pattern=None, **kw):
        self.pattern = pattern
        if self.pattern is not None:
            next_sec = self.pattern.next_sec
        else:
            next_sec = lambda : None
        left_ds = FODOLattice(dsfodo_halfcell1, dsfodo_halfcell2, 
                              ncells=ncells_ds, pattern=pattern, 
                              begin_qp=True)
        arc = FODOLattice(fodo_halfcell1, fodo_halfcell2, 
                          ncells=ncells, pattern=pattern, 
                          begin_qp=True)
        arc += arc.fodo_halfcell1.quad_seq.update()
        next_sec()
        right_ds = FODOLattice(dsfodo_halfcell2, dsfodo_halfcell1, 
                               ncells=ncells_ds, pattern=pattern,
                               begin_qp=False)
        self.left_ds = left_ds
        self.arc = arc
        self.right_ds = right_ds
        Sequence.__init__(self, Sequence()+left_ds+arc+right_ds, **kw)

if __name__ == "__main__":
    pattern = ArcPattern()
    QF = Sequence([
        {"type": "MSF", "l": "L_SX", "K2": "K2SF"},
        {"type": "", "l": "DL_QQ"},
        {"type": "MQF", "l": "L_QP", "K1": "K1QF"},
        {"type": "", "l": "DL_QQ"},
        {"type": "BPM", "l": "L_BPM"},
        {"type": "", "l": "DL_QQ"},
        {"type": "CORR", "l": "L_CORR"},
        ], length="L_SSS")
    QD = Sequence([
        {"type": "MSD", "l": "L_SX", "K2": "K2SD"},
        {"type": "", "l": "DL_QQ"},
        {"type": "MQD", "l": "L_QP", "K1": "K1QD"},
        {"type": "", "l": "DL_QQ"},
        {"type": "BPM", "l": "L_BPM"},
        {"type": "", "l": "DL_QQ"},
        {"type": "CORR", "l": "L_CORR"},
        ], length="L_SSS")
    MB=Sequence([
        {"type": "MB", "l": "L_MB"}
        ], length="L_MB")
    QFDS = Sequence([
        {"type": "", "l": "L_SX"},
        {"type": "", "l": "DL_QQ"},
        {"type": "MQDSF", "l": "L_QP", "K1": "K1DSQF"},
        {"type": "", "l": "DL_QQ"},
        {"type": "BPM", "l": "L_BPM"},
        {"type": "", "l": "DL_QQ"},
        {"type": "CORR", "l": "L_CORR"},
        ], length="L_SSS")
    QDDS = Sequence([
        {"type": "", "l": "L_SX"},
        {"type": "", "l": "DL_QQ"},
        {"type": "MQDSF", "l": "L_QP", "K1": "K1DSQF"},
        {"type": "", "l": "DL_QQ"},
        {"type": "BPM", "l": "L_BPM"},
        {"type": "", "l": "DL_QQ"},
        {"type": "CORR", "l": "L_CORR"},
        ], length="L_SSS")
    MBDS=Sequence([
        {"type": "MBDS", "l": "L_MBDS"}
        ], length="L_MBDS")
    fodocell1 = FODOHalfCell(ltot_sec="0.5*l_cell",
                             dl_QB="DL_MB_SSS", dl_BB="DL_MB_MB", ndip=0, 
                             quad_seq=QD, dip_seq=MB, 
                             pattern=pattern)
    fodocell2 = FODOHalfCell(ltot_sec="0.5*l_cell",
                             dl_QB="DL_MB_SSS", dl_BB="DL_MB_MB", ndip=0, 
                             quad_seq=QF, dip_seq=MB, 
                             pattern=pattern)
    fodocellds1 = FODOHalfCell(ltot_sec="0.5*l_cellds",
                             dl_QB="DL_MB_SSS", dl_BB="DL_MB_MB", ndip=0, 
                             quad_seq=QDDS, dip_seq=MBDS, 
                             pattern=pattern)
    fodocellds2 = FODOHalfCell(ltot_sec="0.5*l_cellds",
                             dl_QB="DL_MB_SSS", dl_BB="DL_MB_MB", ndip=0, 
                             quad_seq=QFDS, dip_seq=MBDS, 
                             pattern=pattern)
    seq = FODOArc(fodocell1, fodocell2, fodocellds1, fodocellds2, 
                  ncells=1, ncells_ds=1, pattern=pattern, name="arc")
    seq2 = FODOLattice(fodocell1, fodocell2, ncells=1, sec0=1, arc0=3,
                       pattern=pattern)
    seq.print_madx()
 