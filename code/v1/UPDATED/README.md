# General information
Folder forked from
`/eos/project-f/fcc-ee-ce/Ali/UPDATED`

# Instruction on installing Conda env on lxplus-gpu

1. Install XS.yml  # it contains all necessary files we need but not everythings

2. Installation of PyHEADTAIL:
    I.  git clone https://github.com/pycomplete/pyheadtail
    II. pip install -e pyheadtail

3. Installation of sixtracktools
    I.  git clone https://github.com/sixtrack/sixtracktools
    II. pip install -e sixtracktools

4. Installation of PyOpenCL
    In order to use the pyopencl context, the PyOpenCL package needs to be installed. In Anacoda or Miniconda/Miniforge this can be done as follows:

        conda config --add channels conda-forge  # not needed for Miniforge
        conda install pyopencl
        Check that there is an OpenCL installation in the system:

        ls /etc/OpenCL/vendors
        Make the OpenCL installation visible to pyopencl:

        conda install ocl-icd-system
        For the PyOpenCL context we will need the gpyfft and the clfft libraries. For this purpose we need to install cython.

        pip install cython
        Then we can install clfft.

        conda install -c conda-forge clfft
        We locate the library and headers here:

        $ ls ~/miniforge3/pkgs/clfft-2.12.2-h83d4a3d_1/

        # gives: include  info  lib
        (Or locate the directory via find $(dirname $(dirname $(type -P conda)))/pkgs -name "clfft*" -type d .)

        We obtain gpyfft from github:

        git clone https://github.com/geggo/gpyfft
        and we install gpyfft with pip providing extra flags as follows:

        $ pip install --global-option=build_ext --global-option="-I/home/giadarol/miniforge3/pkgs/clfft-2.12.2-h83d4a3d_1/include" --global-option="-L/home/giadarol/miniforge3/pkgs/clfft-2.12.2-h83d4a3d_1/lib" gpyfft/
        Alternatively (if the command above does not work) we can edit the setup.py of gpyfft to provide the right paths to your clfft installation (and potentially the OpenCL directory of your platform):

        if 'Linux' in system:
            CLFFT_DIR = os.path.expanduser('~/miniforge3/pkgs/clfft-2.12.2-h83d4a3d_1/')
            CLFFT_LIB_DIRS = [r'/usr/local/lib64']
            CLFFT_INCL_DIRS = [os.path.join(CLFFT_DIR, 'include'), ] # remove the 'src' part
            CL_INCL_DIRS = ['/opt/rocm-4.0.0/opencl/include']
        And install gpyfft locally.

        pip install -e gpyfft/

5. please check the installation to be correct:

    In terminal:
    $ conda activate XS
    $ python
    $ import cupy
    $ from cupyx.scipy import interpolate

6. without error, it should work fine. Thanks
