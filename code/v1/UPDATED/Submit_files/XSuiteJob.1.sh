#!/bin/bash

cd /afs/cern.ch/work/a/alrajabi/Ali/Code

source /afs/cern.ch/user/a/alrajabi/.bashrc 

conda activate XS

python main.py 5.62e+02 1000000 30000 inj90 GPU

echo -e "\n\n******** LSF job successfully completed!"
