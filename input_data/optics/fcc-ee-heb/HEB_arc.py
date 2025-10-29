# -*- coding: utf-8 -*-
"""
Created on Wed Jan 27 17:49:26 2021

@author: Antoine Chance
@email: antoine.chance@cea.fr
"""

from arc_pattern import ArcPattern
from sequence import Sequence, Element
from FODOCell import FODOHalfCell
from FODOlattice import FODOLattice

from tools import myprint, print_sep

class HEBArc(object):
    def __init__(self, ncells=1, ncells_ds=10, num=1, 
                 ncells_match_ds=3, ncells_arc_ds=3, ndip=2):
        self.ncells = ncells
        self.num = num
        ncells_ds = max(ncells_ds, ncells_match_ds+ncells_arc_ds)
        self.ncells_ds = ncells_ds
        self.ncells_match_ds = ncells_match_ds
        self.ncells_arc_ds = ncells_arc_ds
        self.ncells_mid_ds = self.ncells_ds-ncells_arc_ds-ncells_match_ds
        self.pattern = ArcPattern(arc=num)
        self.ndip = ndip
        self.sequences = self.make_arc()

    def set_arc(self, num):
        self.pattern.set_arc(num)

    def make_arc(self):
        self.pattern.set_sec(1)
        return [self.__make_dis(), self.__make_arc(), 
                self.__make_dis(left=False)]

    def make_fodo(self, pattern=None, marker=None):
        if pattern is None:
            pattern = self.pattern.pattern_marker()
        arc = f"arc_{self.num}"
        QF = Sequence([
            {"type": "MS", "l": "L_MS", "@k2": "K2F"},
            {"type": "", "l": "DL_QQ"},
            {"type": "MQ", "l": "L_MQ", "K1": pattern("K1F")},
            {"type": "", "l": "DL_QQ"},
            {"type": "BPM", "l": "L_BPM"},
            {"type": "", "l": "DL_QQ"},
            {"type": "CORR", "l": "L_CORR", 
             "@hkick": "k.mcbh", "@VKICK": "k.mcbv"},
            ], length="L_SSS")
        QD = Sequence([
            {"type": "MS", "l": "L_MS", "@k2": "K2D"},
            {"type": "", "l": "DL_QQ"},
            {"type": "MQ", "l": "L_MQ", "K1": pattern("K1D")},
            {"type": "", "l": "DL_QQ"},
            {"type": "BPM", "l": "L_BPM"},
            {"type": "", "l": "DL_QQ"},
            {"type": "CORR", "l": "L_CORR", 
             "@hkick": "k.mcbh", "@VKICK": "k.mcbv"},
            ], length="L_SSS")
        if marker is not None:
            QD += Element({"type":"marker", "name": marker, 
                            "l":0}, pattern=lambda x: marker)
        MB=Sequence([
            {"type": "MB", "l": "L_MB", "angle": f"th_mb_{self.num}"}
            ], length="L_MB")
        fodocell1 = FODOHalfCell(ltot_sec="0.5*l_cell_{}".format(arc),
                                 dl_QB="DL_BQ_{}".format(arc), 
                                 dl_BB="DL_MB_MB", ndip=self.ndip, 
                                 quad_seq=QD, dip_seq=MB, 
                                 pattern=self.pattern)
        fodocell2 = FODOHalfCell(ltot_sec="0.5*l_cell_{}".format(arc),
                                 dl_QB="DL_BQ_{}".format(arc), 
                                 dl_BB="DL_MB_MB", ndip=self.ndip, 
                                 quad_seq=QF, dip_seq=MB, 
                                 pattern=self.pattern)
        return (fodocell1, fodocell2)

    def make_fodo_dis(self, pattern=None, marker=None, left=False):
        if pattern is None:
            pattern = self.pattern.pattern_marker()
        if left:
            suf = f"{self.num:d}_left"
            k1fds = "K1FDSL"
            k1dds = "K1DDSL"
        else:
            suf = f"{self.num:d}_right"
            k1fds = "K1FDSR"
            k1dds = "K1DDSR"
        QF = Sequence([
            {"type": "", "l": "L_MS"},
            {"type": "", "l": "DL_QQ"},
            {"type": "MQ", "l": "L_MQ", "K1": pattern(k1fds)},
            {"type": "", "l": "DL_QQ"},
            {"type": "BPM", "l": "L_BPM"},
            {"type": "", "l": "DL_QQ"},
            {"type": "CORR", "l": "L_CORR", 
             "@hkick": "k.mcbh", "@VKICK": "k.mcbv"},
            ], length="L_SSS")
        QD = Sequence([
            {"type": "", "l": "L_MS"},
            {"type": "", "l": "DL_QQ"},
            {"type": "MQ", "l": "L_MQ", "K1": pattern(k1dds)},
            {"type": "", "l": "DL_QQ"},
            {"type": "BPM", "l": "L_BPM"},
            {"type": "", "l": "DL_QQ"},
            {"type": "CORR", "l": "L_CORR", 
             "@hkick": "k.mcbh", "@VKICK": "k.mcbv"}
            ], length="L_SSS")
        if marker is not None:
            QD += Element({"type":"marker", "name": marker, 
                            "l":0}, pattern=lambda x:marker)
        MB=Sequence([
            {"type": "MBDS", "l": "L_MBDS", "angle": "th_mb_ds_{}".format(suf)}
            ], length="L_MBDS")
        fodocell1 = FODOHalfCell(ltot_sec="0.5*l_cell_ds_{}".format(suf),
                                 dl_QB="DL_BQ_DS_{}".format(suf), 
                                 dl_BB="DL_MB_MB", ndip=self.ndip, 
                                 quad_seq=QD, dip_seq=MB, 
                                 pattern=self.pattern)
        fodocell2 = FODOHalfCell(ltot_sec="0.5*l_cell_ds_{}".format(suf),
                                 dl_QB="DL_BQ_DS_{}".format(suf), 
                                 dl_BB="DL_MB_MB", ndip=self.ndip, 
                                 quad_seq=QF, dip_seq=MB, 
                                 pattern=self.pattern)
        return (fodocell1, fodocell2)


    def get_match_dis_arc(self, left=False):
        if left:
            suf = f"DIS_{self.num}_left"
            l = "l"
        else:
            suf = f"DIS_{self.num}_right"
            l = "r"
        seq = Sequence(new_elem=False)
        seq.set_name(f"MATCH_{suf}")
        fodocell1, fodocell2 = self.make_fodo_dis(left=left)

        seq += FODOLattice(fodocell1, fodocell2, 
                           ncells=self.ncells_arc_ds, 
                           begin_qp=True)
        i_match = 2*self.ncells_match_ds+1
        for elem in seq.list_elem:
            if elem["type"].lower() == "mq":
                elem["k1"] = "K1DS{}.a{}.{}".format(l, self.num, i_match)
                i_match +=1
        return seq.update()

    def __make_arc(self):
        fodocell1, fodocell2 = self.make_fodo()
        num = self.pattern.arc
        marker = f"CELL_ARC_{num}"
        fodocellm1, fodocellm2 = self.make_fodo(marker="M.{}".format(marker))
        # i_sx = self.pattern.sec
        ncells = self.ncells 
        seq = Sequence()
        seq += Element({"type":"marker", "name": "S.{}".format(marker), 
                        "l":0}, pattern=lambda x:"S.{}".format(marker))
        seq += FODOLattice(fodocellm1, fodocellm2, 
                          ncells=1, pattern=self.pattern, 
                          begin_qp=True)
        seq += Element({"type":"marker", "name": "E.{}".format(marker), 
                        "l":0}, pattern=lambda x:"E.{}".format(marker))
        seq += FODOLattice(fodocell1, fodocell2, 
                          ncells=ncells-1, pattern=self.pattern, 
                          begin_qp=True)
        seq += fodocell1.quad_seq.update()
        # for elem in seq.list_elem:
        #     if elem["type"].lower() == "ms":
        #         if elem["k2"] == "K2F":   
        #             elem["k2"] = "K2F.a{}.{}".format(num, i_sx)
        #         elif elem["k2"] == "K2D":
        #             elem["k2"] = "K2D.a{}.{}".format(num, i_sx)
        #         i_sx +=1
        self.pattern.next_sec()
        self.length_arc = seq.length
        seq.set_name("ARC_{}".format(num))
        seq.set_length("L_ARC_{}".format(num))
        return seq

    def __make_dis(self, left=True):
        fodocell1, fodocell2 = self.make_fodo_dis(left=left)
        num = self.pattern.arc
        if left:
            marker = f"CELL_DIS_{num}_left"
            fodocellm1, fodocellm2 = self.make_fodo_dis(
                left=left, marker="M.{}".format(marker))
        else:
            marker = f"CELL_DIS_{num}_right"
            fodocellm1, fodocellm2 = self.make_fodo_dis(
                left=left, marker="M.{}".format(marker))
        if left:
            seq_match = FODOLattice(fodocell1, fodocell2, 
                                    ncells=self.ncells_match_ds, 
                                    pattern=self.pattern, begin_qp=left)
            seq_mid = Sequence()
            seq_mid += Element({"type":"marker", "name": "S.{}".format(marker), 
                            "l":0}, pattern=lambda x:"S.{}".format(marker))
            seq_mid += FODOLattice(fodocellm1, fodocellm2, 
                                  ncells=1, 
                                  pattern=self.pattern, begin_qp=left)
            seq_mid += Element({"type":"marker", "name": "E.{}".format(marker), 
                            "l":0}, pattern=lambda x:"E.{}".format(marker))
            seq_mid += FODOLattice(fodocell1, fodocell2, 
                                  ncells=self.ncells_mid_ds-1, 
                                  pattern=self.pattern, begin_qp=left)
            seq_arc = FODOLattice(fodocell1, fodocell2, 
                                   ncells=self.ncells_arc_ds, 
                                   pattern=self.pattern, begin_qp=left)
            i_match = 1
            for elem in seq_match.list_elem:
                if elem["type"].lower() == "mq":
                    elem["k1"] = "K1DSL.a{}.{}".format(num, i_match)
                    i_match +=1
            for elem in seq_arc.list_elem:
                if elem["type"].lower() == "mq":
                    elem["k1"] = "K1DSL.a{}.{}".format(num, i_match)
                    i_match +=1
            seq = Sequence()
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"S.DIS_LEFT.a{}".format(num))
            seq += seq_match
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"E1.DIS_LEFT.a{}".format(num))
            seq += seq_mid
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"S1.DIS_LEFT.a{}".format(num))
            seq += seq_arc
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"E.DIS_LEFT.a{}".format(num))
            seq.set_name("DIS_LEFT.a{}".format(num))
        else:
            seq_arc = FODOLattice(fodocell2, fodocell1, 
                                  ncells=self.ncells_arc_ds, 
                                  pattern=self.pattern, begin_qp=left)
            seq_mid = fodocell2.make_sequence(begin_qp=left)
            self.pattern.next_sec()
            seq_mid += Element({"type":"marker", "name": "S.{}".format(marker), 
                            "l":0}, pattern=lambda x:"S.{}".format(marker))
            seq_mid += FODOLattice(fodocellm1, fodocellm2, 
                                  ncells=1, 
                                  pattern=self.pattern, begin_qp=left)
            seq_mid += Element({"type":"marker", "name": "E.{}".format(marker), 
                            "l":0}, pattern=lambda x:"E.{}".format(marker))
            seq_mid += FODOLattice(fodocell1, fodocell2, 
                                  ncells=self.ncells_mid_ds-2, 
                                  pattern=self.pattern, begin_qp=left)
            seq_mid += fodocell1.make_sequence(begin_qp=left)
            self.pattern.next_sec()
            seq_match = FODOLattice(fodocell2, fodocell1, 
                                    ncells=self.ncells_match_ds, 
                                    pattern=self.pattern, begin_qp=left)
            i_match = 1
            for elem in seq_match.list_elem[::-1]:
                if elem["type"].lower() == "mq":
                    elem["k1"] = "K1DSR.a{}.{}".format(num, i_match)
                    i_match +=1
            for elem in seq_arc.list_elem[::-1]:
                if elem["type"].lower() == "mq":
                    elem["k1"] = "K1DSR.a{}.{}".format(num, i_match)
                    i_match +=1
            seq = Sequence()
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"S.DIS_RIGHT.a{}".format(num))
            seq += seq_arc
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"E1.DIS_RIGHT.a{}".format(num))
            seq += seq_mid
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"S1.DIS_RIGHT.a{}".format(num))
            seq += seq_match
            seq += Sequence([{"type": "marker", "l":0}],
                              pattern=lambda x:"E.DIS_RIGHT.a{}".format(num))
            seq.set_name("DIS_RIGHT.a{}".format(num))
        if left:
            self.length_dis_left = seq.length
            seq.set_length("L_DIS_{}_left".format(num))
        else:
            self.length_dis_right = seq.length
            seq.set_length("L_DIS_{}_right".format(num))
        return seq

    def print_dis_left(self, **kw):
        self.sequences[0].print_madx(**kw)

    def print_arc(self, **kw):
        self.sequences[1].print_madx(**kw)

    def print_dis_right(self, **kw):
        self.sequences[2].print_madx(**kw)

    def print_madx(self, **kw):
        for seq in self.sequences:
            myprint(print_sep(), **kw)
            seq.print_madx(**kw)
    
    def __repr__(self):
        self.print_madx()
    
if __name__ == "__main__":
    heb = HEBArc(num=3)
    heb.print_madx()
    # print(heb.get_match_dis_arc())