from .Global_imports import np, h5py, pickle, os, xp
from datetime import datetime


class SavePhaseMonitor:
    def __init__(self, phaseM=None, mode:str="CPU"):
        self.phaseM = phaseM
        if not os.path.exists('../Results'):
            os.mkdir('../Results')
        # self.h5 = h5py.File(f"../Results/res_{mode}.h5", 'w')
        # self.h5.create_group("twiss")
        # self.h5.create_group("Tune")

    def tune(self):
        self.h5.create_dataset('Tune/qx', data=np.array(self.phaseM.qx, dtype=np.float64))
        self.h5.create_dataset('Tune/qy', data=np.array(self.phaseM.qy, dtype=np.float64))

    def twiss(self):
        for k, v in self.phaseM.twiss.items():
            if isinstance(v, np.ndarray):
                self.h5.create_dataset(f'twiss/{k}', data=np.array(v, dtype=np.float))
                # self.h5.create_dataset(f'../Results/twiss/{k}', data=np.array(v, dtype=np.float))
            elif isinstance(v, list):
                self.h5.create_dataset(f'twiss/{k}', data=list(v))
                # self.h5.create_dataset(f'../Results/twiss/{k}', data=list(v))
            elif isinstance(v, np.float):
                self.h5.create_dataset(f'twiss/{k}', data=v)
                # self.h5.create_dataset(f'../Results/twiss/{k}', data=v)
            elif isinstance(v, tuple):
                print(k)
           
        
     # dump data
    @classmethod
    def dump_data(cls, bunch, beam_params, path_to_file):
        
        if not os.path.exists(path_to_file):
            os.mkdir(path_to_file)
            
        hf_bunch = h5py.File(os.path.join(path_to_file, 'bunch.h5'), 'w')
        try :
            dset = hf_bunch.create_dataset('date', data=str(datetime.today()))
            dset = hf_bunch.create_dataset('simulation_soft', data='XSuite')
            for item, value in beam_params.__dict__.items():
                dset = hf_bunch.create_dataset(item, data=value)
            dset = hf_bunch.create_dataset('x', data=bunch.x)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('y', data=bunch.y)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('z', data=bunch.delta)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('xp', data=bunch.px)
            dset.attrs['Units'] = '[rad]'
            dset = hf_bunch.create_dataset('yp', data=bunch.py)
            dset.attrs['Units'] = '[rad]'
            dset = hf_bunch.create_dataset('dp', data=bunch.zeta)
            dset.attrs['Units'] = '[1]'
            hf_bunch.close()
        except:
            hf_bunch.close()

    @classmethod
    def dump_data_means(cls,
                    n_particles:int,
                    parent_fig_directory:str,
                    mom_x:np.array, mom_y:np.array, mom_z:np.array,
                    Q_x:np.array, Q_y:np.array, Q_s:float,
                    mean_x:np.array,mean_y:np.array,mean_z:np.array,
                    mean_xp:np.array,mean_yp:np.array,mean_dp:np.array,
                    sigma_x:np.array,sigma_y:np.array,sigma_z:np.array,
                    sigma_xp:np.array,sigma_yp:np.array,sigma_dp:np.array,
                    epsn_x:np.array, epsn_y:np.array)->None:
        """dump data in fig directory based on Main_FILE.py

        Args:
            bunch (xp.Particles): tracked bunch
            n_particles (int): number of purticles / it can also be the bunch intensity (just for saving)
            parent_fig_directory (str): the main fig path, in our case here is Results/bunch_intensity
        """

        ## Save transverse moments to H5 file
        ## X plane
        hf_x_moments = h5py.File(parent_fig_directory + '/x_moments/x_moments' + str(n_particles / 1e10) + '.h5', 'w')
        dset = hf_x_moments.create_dataset('x_moments', data=mom_x)
        dset.attrs['Units'] = '<x> [m], <x*(z-<z>)> [m**2], ...'
        dset = hf_x_moments.create_dataset('n_particles', data=n_particles)
        dset.attrs['Units'] = '[1]'
        dset = hf_x_moments.create_dataset('Q_s', data=Q_s)
        dset.attrs['Units'] = '[1]'
        dset = hf_x_moments.create_dataset('Q_x', data=Q_x)
        dset.attrs['Units'] = '[1]'
        hf_x_moments.close()

        ## Save transverse moments to H5 file
        ## Y plane
        hf_y_moments = h5py.File(parent_fig_directory + '/y_moments/y_moments' + str(n_particles / 1e10) + '.h5', 'w')
        dset = hf_y_moments.create_dataset('y_moments', data=mom_y)
        dset.attrs['Units'] = '<y> [m], <y*(z-<z>)> [m**2], ...'
        dset = hf_y_moments.create_dataset('n_particles', data=n_particles)
        dset.attrs['Units'] = '[1]'
        dset = hf_y_moments.create_dataset('Q_s', data=Q_s)
        dset.attrs['Units'] = '[1]'
        dset = hf_y_moments.create_dataset('Q_y', data=Q_y)
        dset.attrs['Units'] = '[1]'
        hf_y_moments.close()

        ## Save longitudinal moments to H5 file
        hf_z_moments = h5py.File(parent_fig_directory + '/z_moments/z_moments' + str(n_particles / 1e10) + '.h5', 'w')
        dset = hf_z_moments.create_dataset('z_moments', data=mom_z)
        dset.attrs['Units'] = '<z> [m], <(z-<z>)**2> [m**2], ...'
        dset = hf_z_moments.create_dataset('n_particles', data=n_particles)
        dset.attrs['Units'] = '[1]'
        dset = hf_z_moments.create_dataset('Q_s', data=Q_s)
        dset.attrs['Units'] = '[1]'
        hf_z_moments.close()

        ## Save statistics and parameters to H5 file
        hf_ss = h5py.File(os.path.join(parent_fig_directory, 'Statistics', 'statistics_and_parameters.h5'), 'w')
        dset = hf_ss.create_dataset('mean_x_array', data=mean_x * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('mean_y_array', data=mean_y * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('mean_z_array', data=mean_z * 1e3)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('mean_xp_array', data=mean_xp * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('mean_yp_array', data=mean_yp * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('mean_dp_array', data=mean_dp * 1e2)
        dset.attrs['Units'] = '[%]'
        dset = hf_ss.create_dataset('sigma_x_array', data=sigma_x * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('sigma_y_array', data=sigma_y * 1e6)
        dset.attrs['Units'] = '[um]'
        dset = hf_ss.create_dataset('sigma_z_array', data=sigma_z * 1e3)
        dset.attrs['Units'] = '[mm]'
        dset = hf_ss.create_dataset('sigma_xp_array', data=sigma_xp * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('sigma_yp_array', data=sigma_yp * 1e9)
        dset.attrs['Units'] = '[nrad]'
        dset = hf_ss.create_dataset('sigma_dp_array', data=sigma_dp * 1e2)
        dset.attrs['Units'] = '[%]'
        
        dset = hf_ss.create_dataset('Q_x', data=Q_x)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('Q_y', data=Q_y)
        dset.attrs['Units'] = '[1]'
        dset = hf_ss.create_dataset('Q_s', data=Q_s)
        dset.attrs['Units'] = '[1]'

        dset = hf_ss.create_dataset('epsn_x', data=epsn_x * 1e12)
        dset.attrs['Units'] = '[pm rad]'
        dset = hf_ss.create_dataset('epsn_y', data=epsn_y * 1e12)
        dset.attrs['Units'] = '[pm rad]'

        hf_ss.close()