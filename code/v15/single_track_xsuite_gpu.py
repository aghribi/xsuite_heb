from _classes.utilities52 import _collective_
import os, sys, datetime

os.environ["CFLAGS"] = "-w -Wno-maybe-uninitialized"
wake = bool(int(sys.argv[1]))
ibs = bool(int(sys.argv[2]))
jitter = bool(int(sys.argv[3]))
damper = bool(int(sys.argv[4]))
date = str(datetime.datetime.now())[0:10].replace('-','')

_inputs = {
    'mode' : 'z',
    'n_macroparticles' : int(1000),#int(1e6), # number of macroparticles
    'n_turns' : int(100),#int(60000), # number of turns
    'mode' : 'z', # mode of operation, can be 'z' or 'w' or 'zh' or 'ttbar'
    #'optics_file' : fodo_json, # optics file in json format
    'jitter' : jitter, # boolean
    'ibs' : ibs, # boolean
    'wake' : wake, # boolean
    'transverse_damper' : damper, # boolean
    'detuning' : True, # boolean
    'dispersion' : True, # boolean
    'gaussian_noise' : True, # boolean
    'origin' : 'map', # can be "map" or "lattice" for tracking through the whole lattice or the linear map
    'kernel': 'gpu', # kernel to be used, can be 'cpu' or 'gpu' or 'omp'
    'comp' : 'ccin2p3', # can be 'bench' or 'ccin2p3' or 'lxplus' or 'criann' or 'local'
    'dir_name' : f"{date}_sr1_w{int(wake)}_ibs{int(ibs)}_d{int(damper)}_j{int(jitter)}", # directory name for the output files - can be dropped for default date-based name
    'comments': 'Only synchrotron radiation, jitter is false',
    'bunch': 'matched', # can be 'matched' or 'unmatched'
    }

func = _collective_(_inputs=_inputs)
