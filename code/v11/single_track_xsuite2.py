from _classes.utilities4 import _collective_
import os

os.environ["CFLAGS"] = "-w -Wno-maybe-uninitialized"

_inputs = {
    'mode' : 'z',
    'n_macroparticles' : int(1000),#int(10e6), # number of macroparticles
    'n_turns' : 100,#int(60000), # number of turns
    #'optics_file' : fodo_json, # optics file in json format
    'ibs' : True, # boolean
    'wake' : True, # boolean
    'detuning' : True, # boolean
    'dispersion' : True, # boolean
    'gaussian_noise' : True, # boolean
    'origin' : 'map', # can be "map" or "lattice" for tracking through the whole lattice or the linear map
    'kernel': 'omp', # kernel to be used, can be 'cpu' or 'gpu' or 'omp'
    'comp' : 'bench', # can be 'bench' or 'ccin2p3' or 'lxplus' or 'criann' or 'local'
    'dir_name' : 'delete_me', # directory name for the output files - can be dropped for default date-based name
    'comments': 'testing the classes',
    'bunch': 'matched', # can be 'matched' or 'unmatched'
    }

func = _collective_(_inputs=_inputs)
