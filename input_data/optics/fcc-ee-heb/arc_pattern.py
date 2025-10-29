# -*- coding: utf-8 -*-
"""
Created on Wed Jan 27 11:18:09 2021

@author: Antoine chance
@email: antoine.chance@cea.fr
"""

class ArcPattern(object):
    def __init__(self, arc=1, sec=1, prefix='a'):
        self.arc = arc
        self.sec = sec
        self.prefix = prefix

    def set_arc(self, arc):
        self.arc = arc
        
    def set_sec(self, sec):
        self.sec = sec
        
    def next_arc(self):
        self.arc += 1
        
    def next_sec(self):
        self.sec += 1

    def pattern_marker(self):
        return lambda x: "{}.{}{}".format(
            x, self.prefix, self.arc)
        
    def pattern_qpole(self):
        return lambda x: "{}.{}{}.{:03d}".format(
            x, self.prefix, self.arc, self.sec)
        
    def pattern_dipole(self, dip=0):
        return lambda x: "{}.{}{}.{:03d}{}".format(
            x, self.prefix, self.arc, self.sec, chr(ord('a')+dip))
    
    def pattern_attr(self, x):
        def f(q):
            return "{}.{}{}.{:03d}".format(x, q.prefix, q.arc, q.sec)
        return f
        

if __name__ == "__main__":
    arcpattern = ArcPattern(prefix="b")
    pat_qpole = arcpattern.pattern_qpole()
    pat_dipole = arcpattern.pattern_dipole()
    pat_dipole2 = arcpattern.pattern_dipole(dip=3)
    print(pat_qpole("toto"), pat_dipole("MB"))
    arcpattern.next_arc()
    arcpattern.set_sec(3)
    print(pat_qpole("toto"), pat_dipole2("MB"))
