#=====
#Notes
#=====
# line from lattice
# fcc-ee heb booster

# import libraries
from classes.track_line import track_booster
import sys
import warnings
import json
import numpy as np
import matplotlib.pyplot as plt
if not sys.warnoptions:
    warnings.simplefilter("ignore")

sr   = sys.argv[1] # can be "mean" or "quantum"
wake = sys.argv[2] # wake = 1 => one kick transverse + longitudinal / wake = 2 => two kicks, one in transverse, one in longitudinal
ibs  = sys.argv[3] # can be kinetic, analytic or None
damper = sys.argv[4] # can be True or False
comp  = sys.argv[5] # can be "local", "criann", "lxplus", "ccin2p3"
    
#define parameters
_inputs ={
        'n_macroparticles' : int(10e4),
        ##Offsets in sigma
        'mean_x_init'       : 0, # offset in sigma
        'mean_y_init'       : 0, # offset in sigma
        'nslice'            : 50,
        'n_turns'           : 60_000,
        'bunch_intensity'   : 2.5e10, # particles per bunch
        'wake'              : wake, # wake = 1 => one kick transverse + longitudinal / wake = 2 => two kicks, one in transverse, one in longitudinal
        'Wxy'               : False, # transverse wake / only if wake = 2
        'Wz'                : False, # longitudinal wake / only if wake = 2
        'ibs'               : ibs, # can be kinetic, analytic or None
        'SR'                : sr, # can be "mean" or "quantum"
        'stats'             : True, # calculates and saves statistics in external hdf5 file
        'momenta'           : False, # calculates and saves momenta in external hdf5 file
        'damper_bool'       : damper, # can be True or False
        'damping_time'      : 310, # damper damping time in [s]
        'device'            : 'CPU2', # can be CPU or GPU
        'mode'              : 'z', # mode can be "z", "w", "zh" or "ttbar"
        'comp'              : comp, # can be local, ccin2p3, lxplus or feynman
        'par_from_optics'   : True, # not implemented yet
        'map'               : True, # not implemented yet
        'dir_tag'           : 'param_2024_11_27', 
        'comments'          : 'parameteric wake/sr/ibs tracking from lattice fcc-ee booster',
    }

#track
t = track_booster(_inputs=_inputs)
