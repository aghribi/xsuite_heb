#!/usr/bin/python3
# -*- coding: utf-8 -*-

"""
This is a tool class to generate a set of MADX-X files for the FCC-hh ring.
author: Antoine Chance
email: antoine.chance@cea.fr
"""

import json

class DictFCC(dict):
    """
    Class to load the dictionary of the parameters from a file
    """
    def __init__(self, nf=None):
        if nf is None:
            dict.__init__(self, {})
        elif isinstance(nf, str):
            self.file_input = nf
            try:
                with open(nf, 'r') as f:
                    dict.__init__(self, json.load(f))
            except IOError:
                raise IOError("The file {0} does not exist!".format(nf))    
            except ValueError as e:
                raise ValueError("Error of value in  the file {}: {}!".format(
                    nf,e.message))    
            except:
                raise ValueError("Cannot load the file {0}!".format(nf))    
        elif isinstance(nf, dict):
            dict.__init__(self, nf)
        else:
            raise TypeError("{} has not the right type for DictFCC".format(nf))

    def load(self, nf):
        self.file_input = nf
        print(nf)
        try:
            self.update(DictFCC(nf))
        except:
            DictFCC(nf)

    def save(self, output=None):
        if output is None:
            output=self.file_input
        with open(output, 'w') as f:
            f.write(json.dumps(self,sort_keys=True,indent=3,
                               separators=(',', ': ')))
