
import os, subprocess
import numpy as np
from distutils.dir_util import copy_tree
from shutil import rmtree

main_path = '/afs/cern.ch/work/a/alrajabi/Ali'

WRKDIR = os.path.join(main_path, 'Code')
SubmitDIR = os.path.join(main_path, 'Submit_files/')
RESDIR = os.path.join(main_path, 'Results')
DEVICE = "GPU" # CPU or GPU
num_particle_simulation = int(1e6)
num_turn = int(0.3e5)
mode='inj90'
################################################

def launch():
    delete_folder = True
    if os.path.exists(SubmitDIR) and delete_folder:
        rmtree(SubmitDIR)

    if delete_folder:
        os.mkdir(SubmitDIR)
        os.mkdir(os.path.join(SubmitDIR, 'Outputs'))

    if not os.path.exists('../Results/'):
        os.mkdir('../Results/')
    else:
        rmtree('../Results/')
        os.mkdir('../Results/')
    
    path_to_wake = "../Input_data/Wake/"
    wakes = glob(path_to_wake + "weighted*")
    for item in wakes:
        os.remove(item)
    # n_particles = np.linspace(1e8, 1e12, 31)
   
    n_particles = np.logspace(0, 11, 5)
    
    for i, v in enumerate(n_particles):
        write_executables(SubmitDIR, index=i, bunch_intensity=v)
    write_condor_script(SubmitDIR, njobs=len(n_particles))
    os.chdir(SubmitDIR)
    subprocess.call("condor_submit ./htjob.sub", shell=True)  #-spool
    

def write_executables(directory, index=0, bunch_intensity=int(1e10)):

    with open(directory + f'/XSuiteJob.{index}.sh', 'w+') as file:

        file.write('#!/bin/bash\n')

        file.write('\ncd '+ WRKDIR + '\n')
        file.write('\nsource /afs/cern.ch/user/a/alrajabi/.bashrc \n')
        
        file.write('\nconda activate XS\n')
        
        # file.write('\nulimit -c 0\n')
        # python main.py bunch_intensity=1.0e10, number_of_particles=int(1e4), num_turns=int(1e4), mode='inj90', device='CPU'
        file.write(f"\npython main.py {bunch_intensity:0.2e} {num_particle_simulation} {num_turn} {mode} {DEVICE}\n")

        file.write('\necho -e "\\n\\n******** LSF job successfully completed!"\n')

        
def write_condor_script(directory, njobs=1):
    
    with open(directory + '/htjob.sub', 'w') as file:
        
        file.write('Universe        = vanilla\n')
        file.write('Executable      = XSuiteJob.$(Process).sh\n')
        file.write('getenv          = True\n')
        file.write('notify_user     = Ali.Rajabi@cern.ch\n')
        file.write('notification    = Complete\n')
        file.write('should_transfer_files   = YES\n')
        file.write('when_to_transfer_output = ON_EXIT_OR_EVICT\n')
        file.write('error   = Outputs/err.$(process).txt\n')
        file.write('output  = Outputs/out.$(process).txt\n')
        file.write('log     = Outputs/$(Cluster).log\n')
        file.write('+MaxRuntime = 259200\n') # 86400 = 1 day, 172800 = 2 day, 259200 = 3 days, 604800 7 days
        file.write('RequestCpus  = 2\n') 
        if DEVICE == "GPU": 
            file.write('request_gpus = 1\n') 
        # file.write('requirements = regexp("V100", TARGET.CUDADeviceName)\n')
        file.write('request_memory = 16000\n')
        # file.write('perioAIdic_remove = JobStatus == 1 && CurrentTime-EnteredCurrentStatus > 3600*48')
        file.write('queue {:d}\n'.format(njobs))


if __name__=="__main__":
    
    launch()
