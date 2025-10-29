`srun -p gpu_interactive -t 0-08:00 --mem 2G --gres=gpu:v100:1 --pty bash -i`

`srun -p htc_interactive -t 0-08:00 --mem 100G -n 1 --cpus-per-task 64 --pty bash -i`

`srun -p htc_interactive -t 0-08:00 --mem 100G -n 1 -c 64 --pty bash -i`

`srun -p hpc_interactive -t 0-08:00 --mem 80G -n 1 -c 32 --pty bash -i`

1. Set Up a Local Conda Directory
You can configure Conda to store environments and packages in your home directory.

Run the following commands:

~/conda/envs: This will store your Conda environments in your home directory.
~/conda/pkgs: This will store downloaded packages in your home directory.
2. Create a New Environment
Now, create a new environment using the --prefix option:

Replace my_env with the name of your environment.
Replace python=3.9 with the desired Python version.
3. Activate the Environment
Activate the newly created environment:

conda activate ~/conda/envs/my_env