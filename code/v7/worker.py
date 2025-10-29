from mpi4py import MPI as mpi

comm = mpi.Comm.Get_parent()
rank = comm.Get_rank()
host = 0

print("Host created {} worker!".format(rank))
comm.send(rank, dest=host)

comm.Disconnect()