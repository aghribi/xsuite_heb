from classes.utilities import beam_param2
from classes.track import track_booster
import datetime

sim_param ={
        'n_macroparticles' : int(1e3),
        ##Offsets in sigma
        'mean_x_init'       : 0, # offset in sigma
        'mean_y_init'       : 0, # offset in sigma
        'nslice'            : 50, # number of slices
        'n_turns'           : 100, # number of turns
        'bunch_intensity'   : 4.5e10, # particles per bunch
        'damping_time'      : 310, # damper damping time
        'wake'              : False, # activate or deactivate wake. Can be True or False
        'ibs'               : 'analytic', # can be kinetic, analytic or None
        'SR'                : 'mean', #can be 'mean', 'quantum' or None 
        'stats'             : True, # calculates and saves statistics in external hdf5 file
        'momenta'           : False, # calculates and saves momenta in external hdf5 file
        'damper'            : False, # can be True or False
        'damping_time'      : 310, # damper damping time in [s]
        'device'            : 'GPU', # can be CPU or GPU
        'mode'              : 'z', # mode can be "z"m "w", "zh" or "ttbar"
        'comp'              : 'lxplus', # can be local, ccin2p3, lxplus or feynman
        'par_from_optics'   : True, # build the linesegment map with inputs taken directly from the lattice
        'map'               : False, # choose to build a line segment map. If False, then take the lattice
        'dir_tag'           : str(datetime.datetime.today()).replace('-','').replace(' ', '').replace(':','')[:-9]
    }
tr_ibs = track_booster(_inputs=sim_param)