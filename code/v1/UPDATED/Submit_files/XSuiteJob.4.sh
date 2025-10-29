#!/bin/bash

cd /afs/cern.ch/work/a/alrajabi/Ali/Code

source /afs/cern.ch/user/a/alrajabi/.bashrc 

conda activate XS

python main.py 1.00e+11 1000000 30000 inj90 GPU

echo -e "\n\n******** LSF job successfully completed!"
