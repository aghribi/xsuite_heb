# -*- coding: utf-8 -*-
"""
Created on Wed Jan 27 17:49:26 2021

@author: Antoine Chance
@email: antoine.chance@cea.fr
"""

import numpy as np

from arc_pattern import ArcPattern
from sequence import Sequence, Element

from tools import myprint, print_sep, FODO_param

class HEBInsertion(Sequence):
    def __init__(self, tot_length, lqp, num=1, l_cells=100., 
                 l_cells_ms=None, n_cells_ms=2, pattern=None,
                 mux=0.25, muy=0.25,
                 **kw):
        self.tot_length = tot_length
        self.lqp = lqp
        if pattern is None:
            self.pattern = ArcPattern(arc=num, prefix="s")
        else:
            self.pattern = pattern
        self.num = num
        self.l_cells = l_cells
        self.l_cells_ms = l_cells_ms
        self.n_cells_ms = n_cells_ms
        self.mux = mux
        self.muy = muy
        self.init_length()
        self.init_qp()
        self.init_strength()
        Sequence.__init__(self, self.make_seq(), pattern=self.pattern, **kw)
        
    def init_length(self):
        if self.l_cells_ms is None:
            n_cells = int((self.tot_length-self.lqp)/self.l_cells)
            self.l_cells = (self.tot_length-self.lqp)/n_cells
            self.l_cells_ms = self.l_cells
            self.n_cells = int(n_cells-2*self.n_cells_ms)
        # else:
        #     ltot = self.tot_length-2*self.n_cells_ms*self.l_cells_ms
        #     self.n_cells = int((ltot-self.lqp)/self.l_cells)
        #     self.l_cells = (ltot-self.lqp)/self.n_cells
        else:
            ltot = self.tot_length-2*self.n_cells_ms*self.l_cells_ms
            self.n_cells = int(np.round((ltot-self.lqp)/self.l_cells))
            lfodo = self.n_cells*self.l_cells
            self.l_cells_ms = (self.tot_length-self.lqp-lfodo)/self.n_cells_ms/2

    def init_strength(self):
        self.guess_values = FODO_param(self.l_cells,0.,
                                       mux=self.mux, muy=self.muy)

    def init_qp(self, pattern=None):
        if pattern is None:
            pattern = self.pattern.pattern_marker()
        self.QF = Sequence([
                {"type": "BPM", "l": "L_BPM"},
                {"type": "", "l": "DL_QQ"},
                {"type": "MQ", "l": "L_MQ", "K1": pattern("K1F")},
                {"type": "", "l": "DL_QQ"},
                {"type": "CORR", "l": "L_CORR"},
                ], length="L_SSS2", pattern=self.pattern.pattern_qpole())
        self.QD = Sequence([
                {"type": "BPM", "l": "L_BPM"},
                {"type": "", "l": "DL_QQ"},
                {"type": "MQ", "l": "L_MQ", "K1": pattern("K1D")},
                {"type": "", "l": "DL_QQ"},
                {"type": "CORR", "l": "L_CORR"},
                ], length="L_SSS2", pattern=self.pattern.pattern_qpole())

    def get_fodo(self):
        num = self.pattern.arc
        seq = Sequence(name="CELL_S{}".format(num))#, new_elem=False)
        seq += Element({"type":"", 
                        "l":"0.5*L_CELL_S{}-L_SSS2".format(num)})
        seq += self.QF.update()
        self.pattern.next_sec()
        seq += Element({"type":"", 
                        "l":"0.5*L_CELL_S{}-L_SSS2".format(num)})
        seq += self.QD.update()
        self.pattern.next_sec()
        return seq
        

    def make_seq(self, pattern=None):
        num = self.pattern.arc
        if pattern is None:
            pattern = self.pattern.pattern_marker()
        seq = Sequence()
        self.pattern.set_sec(1)
        for _ in np.arange(self.n_cells_ms):
            seq += Element({"type":"", 
                            "l":"0.5*L_CELL_MS{}-L_SSS2".format(num)})
            seq += self.QF.update()
            self.pattern.next_sec()
            seq += Element({"type":"", 
                            "l":"0.5*L_CELL_MS{}-L_SSS2".format(num)})
            seq += self.QD.update()
            self.pattern.next_sec()
        for i in np.arange(self.n_cells-1):
            seq += Element({"type":"", 
                            "l":"0.5*L_CELL_S{}-L_SSS2".format(num)})
            seq += self.QF.update()
            self.pattern.next_sec()
            seq += Element({"type":"", 
                            "l":"0.5*L_CELL_S{}-L_SSS2".format(num)})
            seq += self.QD.update()
            if i==self.n_cells//2-1:
                seq += Element({"type":"marker", "name": "s.cell_s{}".format(num), 
                                "l":0})                
            if i==self.n_cells//2:
                seq += Element({"type":"marker", "name": "e.cell_s{}".format(num), 
                                "l":0})                
            self.pattern.next_sec()
        seq += Element({"type":"", 
                         "l":"0.5*L_CELL_S{}-L_SSS2".format(num)})
        seq += self.QF.update()
        self.pattern.next_sec()
        seq += Element({"type":"", 
                         "l":"0.5*L_CELL_S{}-L_SSS2".format(num)})
        for _ in np.arange(self.n_cells_ms):
            seq += self.QD.update()
            self.pattern.next_sec()
            seq += Element({"type":"", 
                            "l":"0.5*L_CELL_MS{}-L_SSS2".format(num)})
            seq += self.QF.update()
            self.pattern.next_sec()
            seq += Element({"type":"", 
                            "l":"0.5*L_CELL_MS{}-L_SSS2".format(num)})
        ix = 1
        for elem in seq.list_elem:
            if "k1" in elem:
                elem["k1"] = "{}.l{}".format(pattern("k1"), ix)
                ix += 1
            if ix>2*self.n_cells_ms: break
        ix = 1
        for elem in seq.list_elem[::-1]:
            if "k1" in elem:
                elem["k1"] = "{}.r{}".format(pattern("k1"), ix)
                ix += 1
            if ix>2*self.n_cells_ms: break
        return seq

    def print_macro_match(self, **kw):
        myprint(print_sep(), **kw)
        myprint("""MATCH_CELL_s{num}(QX_TAR, QY_TAR): MACRO = {{
            use, sequence = cell_s{num};
            match, sequence=cell_s{num};
            VARY, NAME=K1F.S{num}, lower=0;
            VARY, NAME=K1D.S{num}, upper=0;
            GLOBAL,SEQUENCE=CELL_S{num},Q1=QX_TAR,Q2=QY_TAR;
            JACOBIAN,CALLS=10,TOLERANCE=1.0E-12;
            ENDMATCH;            
                }};""".format(
            num=self.pattern.arc), **kw)

    def print_macro_save(self, **kw):
        myprint(print_sep(), **kw)
        num=self.pattern.arc
        list_param = ["alfx", "betx", "alfy", "bety", "dx", "dpx", "dy", "dpy"]
        twiss = ",".join(["tw_ip{}->{}".format(num, x) for x in list_param])
        tw = "\n".join(["{0}_tw_ip{1} = tw_ip{1}->{0};".format(
            x, num) for x in list_param])
        myprint("""SAVE_IP{num}(): MACRO = {{
            use, sequence = cell_s{num};
            SAVEBETA, LABEL=TW_IP{num}, PLACE=#e;
            PRINT,TEXT="SAVES TWISS FUNCTIONS AT IP{num}";
            TWISS;
            value, {twiss};
            {tw}
            }};""".format(num=num, twiss=twiss, tw=tw), **kw)

    def print_length(self, **kw):
        num=self.pattern.arc
        myprint(print_sep(), **kw)
        myprint("REAL CONST L_CELL_MS{} = {};".format(num, self.l_cells_ms), 
                **kw)
        myprint("REAL CONST L_CELL_S{} = {};".format(num, self.l_cells),
                **kw)
            
    def print_seq_file(self, **kw):
        self.print_length(**kw)
        self.print_madx(**kw)
        myprint(print_sep(), **kw)
        myprint("""use ,sequence = {seq};
                seqedit, sequence = {seq};
                flatten;
                install, element=ip{num}, class=marker, at={length}/2;
                flatten;
                endedit;
                use ,sequence = {seq};
                seqedit, sequence = {seq};
                extract, sequence={seq}, from=s.cell_s{num}, to=e.cell_s{num}, newname = cell_s{num};
                endedit;
                use ,sequence = {seq};""".format(
                seq=self.name_seq, 
                num=self.pattern.arc, length=self.length), **kw)
        #self.get_fodo().print_madx(**kw)
        # num=self.pattern.arc
        # self.print_macro_match(**kw)
        # self.print_macro_save(**kw)
        # myprint(print_sep(), **kw)
        # myprint("""IF (WITH_MATCH_s{num} == 1) {{
        #     exec, MATCH_CELL_s{num}(QX_CELL_S{num}, QY_CELL_S{num});
        #     exec, SAVE_IP{num}();
        #     }};""".format(num=num))

    def print_strength_file(self, **kw):
        lqp = self.lqp
        myprint("k1f.s{} = {};".format(
            self.num, 1./self.guess_values["f1"]/lqp), **kw)
        myprint("k1d.s{} = {};".format(
            self.num, -1./self.guess_values["f2"]/lqp), **kw)
        for val in np.arange(self.n_cells_ms):            
            myprint("k1.s{0}.l{1} := k1f.s{0};".format(
                self.num, 2*val+1), **kw)
            myprint("k1.s{0}.l{1} := k1d.s{0};".format(
                self.num, 2*val+2), **kw)
        for val in np.arange(self.n_cells_ms):            
            myprint("k1.s{0}.r{1} := k1f.s{0};".format(
                self.num, 2*val+1), **kw)
            myprint("k1.s{0}.r{1} := k1d.s{0};".format(
                self.num, 2*val+2), **kw)
                
if __name__ == "__main__":
    heb = HEBInsertion(1400, 1.0, name="LSS", length="L_LSS")
    heb.print_seq_file()