from _classes.utilities5 import _collective_
import os

os.environ["CFLAGS"] = "-w -Wno-maybe-uninitialized"

_inputs = {
    'mode' : 'z',
    'n_macroparticles' : int(10e6), # number of macroparticles
    'n_turns' : int(100), # number of turns
    #'optics_file' : fodo_json, # optics file in json format
    'jitter' : False, # boolean
    'ibs' : False, # boolean
    'wake' : False, # boolean
    'transverse_damper' : True, # boolean
    'detuning' : True, # boolean
    'dispersion' : True, # boolean
    'gaussian_noise' : True, # boolean
    'origin' : 'map', # can be "map" or "lattice" for tracking through the whole lattice or the linear map
    'kernel': 'omp', # kernel to be used, can be 'cpu' or 'gpu' or 'omp'
    'comp' : 'ccin2p3', # can be 'bench' or 'ccin2p3' or 'lxplus' or 'criann' or 'local'
    'dir_name' : "_20250502_SRnJ", # directory name for the output files - can be dropped for default date-based name
    'comments': 'Only synchrotron radiation, jitter is false',
    'bunch': 'matched', # can be 'matched' or 'unmatched'
    }

func = _collective_(_inputs=_inputs)
