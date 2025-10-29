# -*- coding: utf-8 -*-
"""
Created on Tue Jun 22 10:03:38 2021

@author: Achance
"""
import numpy as np

from tools import myprint, print_sep

class BareSeq():
    def __init__(self, name_seq):
        self.name_seq = name_seq
        self.dict_const = {}
        self.dict_values = {}
        self.dict_expression = {}
        self.dict_elem = {}
        self.list_others = []
        self.list_seq = []
        self.sequence =[]
        self.read_seq()
        
    def read_seq(self):
        with open(self.name_seq, "r") as seq_file:
            is_sequence = False
            lines = seq_file.read().split(';')
            for line in lines:
                l = line.lower().strip()
                if not is_sequence: 
                    if "sequence" in l:
                        is_sequence = True
                        self.list_seq.append(l)
                    elif "const" in l:
                        l = line.replace("const", "")
                        vals = l.split("=", maxsplit=1)
                        self.dict_const[vals[0].strip()] = vals[1].strip()
                    elif ":" in l:
                        vals = l.split(":", maxsplit=1)
                        if vals[1].strip().startswith("="):
                            vals[1] = vals[1][1:]
                            self.dict_expression[vals[0].strip()] = vals[1].strip()
                        else:
                            self.dict_elem[vals[0].strip()] = vals[1].strip()
                    elif "=" in l:
                        vals = l.split("=", maxsplit=1)
                        self.dict_values[vals[0].strip()] = vals[1].strip()
                    else:
                        self.list_others.append(l)
                else:
                    self.list_seq.append(l)
                    
    def sort_elem(self):
        list_key0 = sorted(self.dict_elem.keys())
        sorted_key = []
        while len(list_key0)>0:
            list_class = np.unique([
                self.dict_elem[x].split(",",maxsplit=1)[0].strip().strip(";") \
                    for x in list_key0])
            list_key = []
            list_key1 = []
            for key in list_key0:
                if key not in list_class:
                    list_key.append(key)
                else:
                    list_key1.append(key)
            list_key0 = list_key1
            sorted_key = np.append(list_key, sorted_key)
        return sorted_key
        
                    
    def print_head(self, with_cons=True, with_elem=True, with_values=True,  
                   with_other=True, **kw):
        if with_cons:
            myprint(print_sep(), **kw)
            myprint(print_sep(txt=" Constants "), **kw)
            myprint(print_sep(), **kw)
            for key in sorted(self.dict_const.keys()):
                myprint("const {} = {};".format(key, self.dict_const[key]), **kw)
        if with_values:
            myprint(print_sep(), **kw)
            myprint(print_sep(txt=" Values "), **kw)
            myprint(print_sep(), **kw)
            for key in sorted(self.dict_values.keys()):
                myprint("{} = {};".format(key, self.dict_values[key]), **kw)
            myprint(print_sep(), **kw)
            myprint(print_sep(txt=" Expression "), **kw)
            myprint(print_sep(), **kw)
            for key in sorted(self.dict_expression.keys()):
                myprint("{} := {};".format(key, self.dict_expression[key]), **kw)
        if with_elem:
            myprint(print_sep(), **kw)
            myprint(print_sep(txt=" Elements "), **kw)
            myprint(print_sep(), **kw)
            for key in self.sort_elem():
                myprint("{} : {};".format(key, self.dict_elem[key]), **kw)
        if with_other:
            if len(self.list_others)>0:
                myprint(print_sep(), **kw)
                myprint(print_sep(txt=" Others "), **kw)
                myprint(print_sep(), **kw)
                for val in self.list_others: myprint(val + ";", **kw)
    
    def print_seq(self, with_elem=True, **kw):
        myprint(print_sep(), **kw)
        myprint(print_sep(txt=" Sequences "), **kw)
        myprint(print_sep(), **kw)
        for l in self.list_seq:
            val = l
            if (":" in l) and not ("sequence" in l) and with_elem:
                vals = l.split(":", maxsplit=1)
                # if vals[0].strip() in self.dict_elem:
                #     vals2 = vals[1].split(",", maxsplit=1)
                #     val = "{}, {}".format(
                #         vals[0].strip(), vals2[-1].strip())
                vals2 = vals[-1].strip().split(",")
                for field in vals2:
                    if field.strip().startswith("at"):
                        val = "{}, {};".format(
                            vals[0].strip(), field.strip())                    
            if len(val.strip())>0:
                myprint(val + ";", **kw)
            else:
                myprint("",**kw)

    def write_head(self, file_name, **kw):
        kw1 = dict(kw)
        with open(file_name, "w") as file_out:
            kw1["out"] = file_out
            self.print_head(**kw1)

    def write_seq(self, file_name, **kw):
        kw1 = dict(kw)
        with open(file_name, "w") as file_out:
            kw1["out"] = file_out
            self.print_seq(**kw1)            

    def write_all(self, file_name):
        with open(file_name, "w") as file_out:
            self.print_head(out=file_out)            
            self.print_seq(out=file_out)            

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument("file_input", help="the input seq file", type=str)
    parser.add_argument("file_output", help="the output pattern", type=str)
    args = parser.parse_args()
        
    mySeq = BareSeq(args.file_input)
    mySeq.write_head(args.file_output+".ele", with_cons=True, 
                     with_elem=True, with_values=False,  with_other=False)    
    mySeq.write_head(args.file_output+".str", with_cons=False, 
                     with_elem=False)    
    mySeq.write_seq(args.file_output+".seq", with_elem=True)    
    # mySeq.write_all("madx/FCCee_heb_v2.seq")    
