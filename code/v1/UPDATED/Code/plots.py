import numpy as np
import matplotlib.pyplot as plt
import h5py

def pxyz(device):
    path = f"../Results/XYZ_results_{device}.h5"
    with h5py.File(path, "r") as file:
        key = list(file.keys())[0]
        data = np.array(file[key])
    z = data[:, 1]
    x = data[:, 2]
    y = data[:, 3]

    path = f"../Results/PXYZ_results_{device}.h5"
    with h5py.File(path, "r") as file:
        key = list(file.keys())[0]
        data1 = np.array(file[key])
    num_turns = np.array(data1[:, 0], dtype=int)
    pz = data1[:, 1]
    px = data1[:, 2]
    py = data1[:, 3]
    plt.figure(figsize=(10, 6))
    plt.scatter(x, px)
    plt.xlabel('x')
    plt.ylabel('px')
    plt.show()

    plt.figure(figsize=(10, 6))
    plt.scatter(z, pz)
    plt.xlabel('z')
    plt.ylabel('pz')
    plt.show()

    # plt.figure(figsize=(10, 6))
    # plt.scatter(num_turns, z)
    # plt.xlabel('number of turn')
    # plt.ylabel('pz')
    # plt.show()

def xyz(device):
    path = f"../Results/XYZ_results_{device}.h5"
    with h5py.File(path, "r") as file:
        key = list(file.keys())[0]
        print(key)
        data = np.array(file[key])
    # print(data)
    num_turns = np.array(data[:, 0], dtype=int)
    z = data[:, 1]
    x = data[:, 2]
    y = data[:, 3]
    plt.figure(figsize=(8, 8))
    plt.ticklabel_format(axis="both", style="sci", scilimits=(-5,-5))
    plt.scatter(x, y)
    plt.xlabel('x')
    plt.ylabel('y')
    plt.xlim([-5e-5, 5e-5])
    plt.ylim([-5e-5, 5e-5])
    plt.show()

    plt.figure(figsize=(10, 6))
    plt.scatter(z, x)
    plt.xlabel('z')
    plt.ylabel('x')
    plt.show()

    plt.figure(figsize=(10, 6))
    plt.scatter(num_turns, z)
    plt.xlabel('number of turn')
    plt.ylabel('z')
    plt.show()

def phasor(device):
    path_phaseM = f"../Results/res_{device}.h5"
    with h5py.File(path_phaseM, "r") as file:
        key = list(file.keys())
        qx = np.array(file['Tune/qx'])
        qy = np.array(file['Tune/qy'])

    # print(qx.shape)
    # print(qx[100])
    plt.scatter(qx, qy)
    plt.xlim([0, 1])
    plt.ylim([0, 1])
    plt.xlabel('qx')
    plt.ylabel('qy')
    plt.show()

if __name__ == '__main__':
    device = "GPU"   # GPU or CPU
    phasor(device)
    pxyz(device)
    xyz(device)