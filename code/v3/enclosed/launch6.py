# import libraries
from track6 import track_booster2
import numpy as np
import matplotlib.pyplot as plt
import h5py
import json

# simulation parameters
param0 = {
    'n_macroparticles' : int(1e3),
    ##Offsets in sigma
    'mean_x_init'        : 0, # offset in sigma
    'mean_y_init'        : 0, # offset in sigma
    'nslice'             : 50,
    'n_turns'            : 10,
    'bunch_intensity'    : 2.5e10, # particles per bunch
    'damping_time'       : 310, # damper damping time
    'Wxy'               : False, # transverse wake
    'Wz'                : False, # longitudinal wake
    'comemnts'          : 'testing'
    }

# no IBS, no wake, no damper
filename = 'SR_20241025.json'
track_booster2(damper=False, wake=False, ibs=None, mode='z', sim_param=param0, device='CPU', filename=filename)