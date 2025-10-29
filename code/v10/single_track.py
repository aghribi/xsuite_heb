# version notes 
# for single values
import datetime
import sys
import numpy as np
from _classes.utilities2 import twake4_

n_particles = 2.5e10 # nominal value
wake = True
scale_wake = 1
copper = True
n_turns = int(6e4)
# n_turns = 10 #
r_pipe = 30 # mm # default
mode = sys.argv[1]
n_slices = int(sys.argv[2])
date = str(datetime.datetime.now())[0:10].replace('-','')
d_ = {
    'wake' : wake,
    'n_turns' : n_turns,
    'mode' : mode,
    # 'copper' : copper,
    'jitter' : False,
    # 'r_pipe' : r_pipe,
    # 'alpha' : 1.5e-5, # test
    # 'dir_name' : 'jitter/cu_rp' + str(r_pipe) + '_np' + str(n_particles*1e-10).replace('.','_'),
    "scale_wake" : scale_wake,
    'dir_name' : date + '_phd_beanchmark_nsclices_'+str(int(n_slices)),
    # 'dir_name' : 'delete_me',
    "comp" : "bench",
    "n_slices" : n_slices,
}
T = twake4_(d=d_)
# print(T.L_wakefile_columns)
# print(T.Vtot)
