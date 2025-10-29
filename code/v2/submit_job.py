import os,json,shutil,stat,sys
import numpy as np

python_script_source_path = '/afs/cern.ch/work/m/mmiglior/private/xsuite/2024/2024_02_test1.py' #TODO folder of the script you would like to run
python_script_name = os.path.basename(python_script_source_path)

n_tab = np.linspace(0, 3e11, 16)

# We iterate the launching to HTC. Here we launch one script per intensity N.
for i, N in enumerate(n_tab):
    N = int(N)
    settings = {}
    settings['N'] = N
    
    # Set some parameters that you would like to store in the file name
    settings['n_macroparticles'] = int(1e6)  # 1e4

    settings['Qx'] = 214.158
    settings['Qy'] = 214.200
    settings['chroma'] = 10.0, 10.0  # x and y

    settings['circumference'] = 90.658816e3
    settings['momentumCompaction'] = 28.6e-06

    settings['physemit_x'] = 0.71e-9
    settings['physemit_y'] = 1.42e-12
    settings['beta_x'] = settings['circumference']/(2*np.pi*settings['Qx'])
    settings['beta_y'] = settings['circumference']/(2*np.pi*settings['Qy'])
    settings['sigma_e0'] = 0.039e-2

    ##Offsets in sigma
    settings['mean_x_init'] = 0.0
    settings['mean_y_init'] = 0.0

    settings['p0c'] = 45.6e9

    settings['nslice'] = 500
    settings['n_turns'] = 50000

    # Create a folder to contain all the files related to the jobs with the parameters in the name.
#    simKey = f"mcrprt_{settings['n_macroparticles']}_Qx_{settings['Qx']}_Qy_{settings['Qy']}_mcfact_{settings['momentumCompaction']}_INTY_{N}" 
    # Create a folder to contain all the files related to the jobs with the intensity in the name.
    simKey = "{:.2e}".format(N)

    # Create the path to the two directories that we use for saving the results (for me EOS and AFS directories)
    # Simulation key and existing folders where the new foolders will be created are both stored in the 'settings' dictionary, that will be accessible in the HTC job. 
    settings['simKey'] = simKey
    settings['output_directory_afs'] = os.path.join('/afs/cern.ch/work/m/mmiglior/private/xsuite/2024/FCC_test', settings['simKey'])
    settings['output_directory_eos'] = os.path.join('/afs/cern.ch/user/m/mmiglior/private/eos/2024_Xsuite/02_test/transv_long_fb_chroma10', settings['simKey'])

    # Creating the output file name .npz (can be done with other types like .h5) is and extension for compressed binary files. We pass this the dictionary 'settings' that will contain all the elements that the script in the HTC job will need.

    # We check if the new directories already exists in EOS/AFS. Avoids overwriting.
    if os.path.exists(settings['output_directory_afs']):
        print(settings['output_directory_afs'], 'already exists')
        continue
    if os.path.exists(settings['output_directory_eos']):
        print(settings['output_directory_eos'], 'already exists')
        continue

    # We create the job file that I will store in this case in my AFS folder
    job_file_name = os.path.join(settings['output_directory_afs'], 'htcondor.job')

    # We create the EOS directory. We create a directory for the source code. We add the AFS source code to the new
    # created directory 'python_script_path'.
    os.makedirs(settings['output_directory_afs'])
    os.makedirs(settings['output_directory_eos'])
    python_script_path = os.path.join(settings['output_directory_afs'], python_script_name)
    shutil.copy(python_script_source_path, python_script_path)

    # Create a .json file in the EOS. We put all the settings (dictionary) in that .json file This will make it readabkle inside the HTC job
    settings_file_path = os.path.join(settings['output_directory_afs'], 'settings.json')
    settings_file_name = os.path.basename(settings_file_path)
    settings_file = open(settings_file_path, 'w')
    json.dump(settings, settings_file)
    settings_file.close()

    # We create a file for the executable bash file .sh and we add it to EOS too. We write the exacuting commands in it so they will be done automatically in the job. We then change the authorizations to enable the exacution: 
    #S_IRUSR  (00400)  read by owner
    #S_IWUSR  (00200)  write by owner
    #S_IXUSR  (00100)  execute/search by owner
    #S_IRGRP  (00040)  read by group
    #S_IWGRP  (00020)  write by group
    #S_IXGRP  (00010)  execute/search by group
    #S_IROTH  (00004)  read by others
    #S_IWOTH  (00002)  write by others
    #S_IXOTH  (00001)  execute/search by others

    bash_script_path = os.path.join(settings['output_directory_afs'], 'htcondor.sh')
    bash_script_name = os.path.basename(bash_script_path)
    bash_script = open(bash_script_path, 'w')
    bash_script.write(
f'''#!/bin/bash\n
echo 'sourcing environement'
export EOS_MGM_URL=root://eosuser.cern.ch
source /afs/cern.ch/user/m/mmiglior/.bashrc
conda activate XS
echo 'Running job'
python {python_script_name}
echo 'Done'
''')
    bash_script.close()
    os.chmod(bash_script_path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IROTH | stat.S_IXOTH)

    # We create the job file for HTC to execute with it. https://htcondor.readthedocs.io/en/latest/users-manual/quick-start-guide.html#a-first-htcondor-job
    job_file_name = os.path.join(settings['output_directory_afs'],'htcondor.job')
    job_file = open(job_file_name,'w')
    job_file.write(
f'''executable        = {bash_script_path}
transfer_input_files  = {python_script_path},{settings_file_path}
output                = {os.path.join(settings['output_directory_afs'],"htcondor.out")}
error                 = {os.path.join(settings['output_directory_afs'],"htcondor.err")}
log                   = {os.path.join(settings['output_directory_afs'],"htcondor.log")}
request_CPUs          = 2
+MaxRuntime           = 172800
queue''')
    job_file.close()

    # submiting the job. For an interactive job (debugging purposes): os.system(f'condor_submit -i {job_file_name}')
    os.system(f'condor_submit {job_file_name}')
    
