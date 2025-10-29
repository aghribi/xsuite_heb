#!/usr/bin/python3
# -*- coding: utf-8 -*-

"""
This is a tool class to generate a set of MADX-X files for the HEB.
author: Antoine Chance
email: antoine.chance@cea.fr
"""

import numpy as np

from fractions import Fraction

from tools import myprint, print_sep

class Pos_seq(dict):
    """
    class to represent the position of the element in the MAD-X sequence
    """
    def __init__(self, pos=None):
        dict.__init__(self)
        if pos is None:
            pos={}
        if isinstance(pos, str):
            pos = pos.replace("->",">")
            pos = pos.replace("-","+-1*")
            pos = pos.replace("/","*1/")
            pos_cut = pos.split("+")
            for elem in pos_cut:
                elem_mult = elem.split("*")
                val = Fraction("1")
                key=[]
                for a in elem_mult:
                    try:
                        b = Fraction(a).limit_denominator(10000)
                        val = val*b
                    except ValueError:
                        key.append(a.strip().upper())
                key = "*".join(key)
                if ((val!=0) and (elem!="")):
                    if key in self.keys():
                        self[key] += val
                    else:
                        self[key] = val
        elif isinstance(pos, dict):
            for (key, value) in pos.items():
                try:
                    b = Fraction(value).limit_denominator(10000)
                    self[key.upper()] = b
                except:
                    continue
        else:
            self[""] = pos

    def copy(self):
        return Pos_seq(self)

    def __add__(self, b):
        aloc = Pos_seq(self)
        bloc = Pos_seq(b)
        for (key, value) in bloc.items():
            if key in aloc.keys():
                aloc[key] += value
            else:
                aloc[key] = value
        for key in list(aloc.keys()):
            if (aloc[key]==0): del aloc[key]
        return aloc

    def __neg__(self):
        aloc = Pos_seq(self)
        for (key, value) in aloc.items():
            aloc[key] = -value
        return aloc

    def __sub__(self,b):
        aloc = Pos_seq(self)
        bloc = Pos_seq(b)
        for (key, value) in bloc.items():
            if key in aloc.keys():
                aloc[key] -= value
            else:
                aloc[key] = -value
        for key in list(aloc.keys()):
            if (aloc[key]==0): del aloc[key]
        return aloc

    def __mul__(self, i):
        aloc = Pos_seq(self)
        try:
            iloc = Fraction(i).limit_denominator(10000)
            for (key, value) in aloc.items():
                aloc[key] = value*iloc
        except:
            print("Warning: multiplication of the position by a non-real value")
        return aloc

    def __repr__(self):
        if (not self): return "0"
        pos = ""
        for key in sorted(self.keys()):
            val = self[key]
            if ((pos!="") and (val>0)):
                sgn="+"
            elif ((val==-1) and (key!='')):
                sgn="-"
            else:
                sgn=""
            key = key.replace(">","->")
            if key=='':
                pos += "{0}{1}".format(sgn,val)
            elif ((val==1) or (val==-1)):
                pos += "{0}{1}".format(sgn,key)
            else:
                pos += "{0}{1}*{2}".format(sgn,val,key)
        return pos

class Element(dict):
    def __init__(self, elem={}, pattern=lambda name: name):
        dict.__init__(self)
        self.pattern = pattern
        if isinstance(elem, dict):
            for key, value in elem.items():
                self[key.lower()] = value
            if "type" not in elem.keys():
                self["type"] = "drift"
            if self["type"] == "":
                self["type"] = "drift"
            if "l" not in elem.keys():
                self["l"] = 0
            if "name" not in elem.keys():                
                if "@name" not in elem.keys():
                    self["@name"] = self["type"]
                self["name"] = pattern(self["@name"])
        elif isinstance(elem, (list, tuple, np.ndarray)):
            assert len(elem)>2, "Items of elem is less than 2"
            self["l"] = elem[0]
            self["type"] = elem[1]
            if self["type"] == "":
                self["type"] = "drift"
            self["name"] = pattern(elem[-1])
        else:
            raise TypeError("Invalid argument for Element")
        self["type"] = self["type"].lower()
        self["name"] = self["name"].lower()
        # keys = list(self.keys())
        # for key in keys:
        #     if key.startswith("@"):
        #         self[key[1:].lower()] = pattern(self[key])

    def set_pattern(self, pattern):
        if pattern is not None: self.pattern = pattern
        self.apply_pattern()

    def apply_pattern(self, pattern=None):
        if pattern is None: pattern = self.pattern
        typ = self["type"].lower()
        if (typ not in ["drift", "set"]):
            for key in list(self.keys()):
                if key.startswith("@"):
                    self[key[1:].lower()] = pattern(self[key])
    
    def copy(self):
        return Element(dict.copy(self), pattern=self.pattern)

class Sequence(object):
    _default_name = "FCC_HEB"
    def __init__(self, list_elem=[], length=None, name=None,
                 new_elem=True,
                 pattern=lambda x:x, next_sec=lambda :None,
                 skip_elem=[]):
        self.skip_elem = []
        self.name_seq = name
        self.content = ""
        self.pattern = pattern
        self.next_sec = next_sec
        if isinstance(list_elem, Sequence):
            self.list_elem = [elem.copy() for elem in list_elem.list_elem]
            self.skip_elem = list(list_elem.skip_elem)
            self.new_elem = list_elem.new_elem
            self.length = None
            for key, value in list_elem.__dict__.items():
                if getattr(self, key, None) is None:
                    setattr(self, key, value)
        elif isinstance(list_elem, Element):
            self.list_elem = [list_elem]
            self.new_elem = new_elem
        elif isinstance(list_elem, (list, tuple)):
            self.new_elem = new_elem
            self.list_elem = []
            for elem in list_elem:
                self.list_elem.append(Element(elem, pattern=pattern))
        else:
            raise TypeError("Invalid argument for Sequence")
        if length is not None: 
            self.length = length
        else:
            self.length = None
        self.skip_elem.extend([elem["type"].lower() \
                               for elem in self.list_elem])
        self.skip_elem.extend([x.lower() for x in skip_elem])
        self.skip_elem = np.unique(self.skip_elem).tolist()
        if self.name_seq is None:
            self.name_seq = Sequence._default_name
        self.make()
        self.set_length(self.length)

    def set_length(self, length):
        self.length = Pos_seq(length)
        elem = Element({"type":"set", "l":self.length})
        if (len(self.list_elem)==0):
            self.list_elem = [elem]
        elif (self.list_elem[-1]["type"].lower()=="set"):
            self.list_elem[-1]["l"] = self.length
        else:
            self.list_elem.append(elem)
        if self.content is not None:
            lines = self.content.split("\n")
            lines[0] = "{}: SEQUENCE, L = {}, REFER = EXIT;".format(
                self.name_seq, self.length).upper()
            self.content = "\n".join(lines)

    def set_value(self, key, val, name=None, pattern=None):
        key = key.lower()
        for elem in self.list_elem:
            if callable(val):
                value = val()
            else:
                value = val
            if name is None:
                if pattern is None:
                    if key in elem.keys(): elem[key] = value
                elif elem["type"] == pattern.lower():
                    elem[key] = value
            elif elem["name"] == name.lower():
                elem[key] = value

    def get_value(self, key, name=None, pattern=None):
        key = key.lower()
        value = []
        for elem in self.list_elem:
            if key in elem.keys():
                if name is None:
                    if pattern is None:
                        value.append([elem["name"], elem[key]])
                    elif elem["type"] == pattern.lower():
                        value.append([elem["name"], elem[key]])
                elif elem["name"] == name.lower():
                    value.append([elem["name"], elem[key]])
        return value

    def set_pattern(self, pattern):
        for elem in self.list_elem:
            elem.set_pattern(pattern)

    def apply_pattern(self, pattern=None):
        for elem in self.list_elem:
            elem.apply_pattern(pattern=pattern)
        self.make()

    def update(self):
        self.apply_pattern()
        return self
    
    def __add__(self, b):
#        bloc = Sequence(b)
        nloc = len(self.list_elem)
        if isinstance(b, Element):
            bloc = Sequence([b])
        else:
            bloc = b
        self.skip_elem.extend(bloc.skip_elem)
        self.list_elem.extend([x.copy() for x in bloc.list_elem])
        for elem in self.list_elem[nloc:]:
            if elem["type"].lower()=="set":
                elem["l"] = Pos_seq(elem["l"])+self.length        
        self.set_length(self.length + bloc.length)
#        self.make()
        return self
    
    def __mul__(self, n):
        assert isinstance(n, int)
        bloc = Sequence()
        aloc = Sequence(self)
        for a in np.arange(n):
            bloc += aloc.update()
            self.next_sec()
        bloc.set_name(self.name_seq)
        return bloc
    
    def make(self, beg=0, new_elem=None):
        # if skip_elem is not None:
        #     self.skip_elem = []
        if new_elem is None: new_elem = self.new_elem
        pos_seq = Pos_seq(beg)
        list_pos = []
        elem_names = [elem["type"].lower() for elem in self.list_elem]
        elem_names.extend(self.skip_elem)
        elem_names = np.unique(elem_names).tolist()
        for elem in self.list_elem:
            if elem["type"].lower()=="set":
                pos_seq = Pos_seq(beg)+elem["l"]
            elif elem["type"].lower()=="drift":
                pos_seq += elem["l"]
            else:
                pos_seq += elem["l"]
                if not new_elem:
                    line = "{}, at={}".format(elem["type"], pos_seq)                    
                elif (elem["name"].lower() in elem_names):
                    line = "{}, at={}".format(elem["name"], pos_seq)                    
                else:
                    line = "{}: {}, at={}".format(
                        elem["name"], elem["type"], pos_seq)
                    elem_names.append(elem["name"].lower())
                keys = dict(elem)
                keys.pop("name")
                keys.pop("l")
                keys.pop("type")
                for key in sorted(keys.keys()):
                    if not key.startswith("@"):
                        line += ", {}:={}".format(key, elem[key])
                line += ";"
                list_pos.append(line.lower())
        if self.length is None: self.length = pos_seq
        list_pos.insert(0, "{}: SEQUENCE, L = {}, REFER = EXIT;".format(
            self.name_seq, self.length).upper())
        list_pos.append("ENDSEQUENCE;")
        self.content = "\n".join(list_pos)
        return self.content
    
    def __repr__(self):
        return self.content

    def set_name(self, name):
        self.name_seq = name
        self.make()

    def print_madx(self, new_elem=None, **kw):
        self.make()
        myprint(print_sep(), **kw)
        myprint(self.content, lower=False, **kw)

if __name__ == "__main__":
    pos_seq = Sequence(
        [{"type": "QP", "l": "L_QP"},
         {"type": "", "l": "L_QQ"},
         {"type": "QP", "l": "L_QP", "name": "QP1"},
         {"type": "drift", "l": "L_QQ"},
         {"type": "set", "l":1},
         {"type": "SX", "l": "L_SX", "k1": "k1_SX", "k2": "k2_SX"}
         ], pattern= lambda x: "{}.a1".format(x), skip_elem=["QP1"])
    pos_seq2 = Sequence(pos_seq)
    pos_seq2.apply_pattern(pattern= lambda x: "{}.b2".format(x))
    pos_seq2.print_madx()        
    pos_seq += pos_seq2
    pos_seq2.print_madx()    
    pos_seq.print_madx()
    pos_seq.set_value("k1", "toto", pattern="qp")
    print(pos_seq.get_value("k1"))    
    print(pos_seq*3)