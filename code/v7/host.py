import sys
from mpi4py import MPI as mpi

if (mpi.COMM_WORLD.Get_size() != 1):
    if (mpi.COMM_WORLD.Get_rank() == 1):
        print("Must be only one Host!")
else:
    N = 3
    comm = mpi.COMM_WORLD.Spawn(sys.executable, args=['worker.py'], maxprocs=N)

    for i in range(N):
        message = comm.recv()
        print("Rank {}, message: {}".format(comm.Get_rank(), message))

    comm.Disconnect()