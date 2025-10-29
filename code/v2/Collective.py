from .Global_imports import (gen, TransverseMap, Chromaticity, AmplitudeDetuning,
                             LinearMap, RFSystems, c, pi, np, pd,
                             wakes, WakeTable,WakeField, UniformBinSlicer,
                             SynchrotronRadiationTransverse, SynchrotronRadiationLongitudinal, os)#, NIBS)

class WAKES:
    def __init__(self, line, twiss, ID:float, limit_z: float, path_to_wake:str):
        self.line = line
        self.limit_z = limit_z
        self.twiss = twiss
        # self.smooth_beta_x = np.sum(twiss['circumference']) / (2*pi*twiss['qx'])
        # self.smooth_beta_y = np.sum(twiss['circumference']) / (2*pi*twiss['qy'])
        self.smooth_beta_x = twiss['betx'][0]
        self.smooth_beta_y = twiss['bety'][0]
        self.circumference = self.twiss['circumference']
        # self.path_to_original_wake = '../Input_data/Wake/Wake_FCC_BOOSTER.csv'
        self.path_to_original_wake = os.path.join(path_to_wake, 'Wake_Bunch_FCC_BOOSTER__25mm_0.2mm.csv')
        self.path_to_weighted_wake = os.path.join(path_to_wake, f'weighted_wake_{ID}.wake')
        self.wake = None
        self._use_wake = False
        self._create_wake = False

    @property
    def use_wake(self):
        return self._use_wake

    @use_wake.setter
    def use_wake(self, item):
        self._use_wake = item
        if item:
            self.use_wakefield()
            print("Wakefields added to the line successfully")
        
    @property
    def create_wake(self):
        return self._create_wake

    @create_wake.setter
    def create_wake(self, item):
        self._use_wake = item
        if item:
            self.load_wakefields()
            self.weight_wake()
            self.creat_wake_element()
            print("Wakefield has been created.")


    def load_wakefields(self, RW=True):
        self.wake = np.genfromtxt(self.path_to_original_wake, skip_header=1, dtype=np.float128)
        if RW:    
            self.wake[:, 0] *= 1e9/c  # ns
            self.wake[:, 1] *= self.twiss['circumference'] * 1e-12  # V/pC
            self.wake[:, 2] *= self.twiss['circumference'] * 1e-12 / 1000 # V/pC/mm
            self.wake[:, 3] *= self.twiss['circumference'] * 1e-12 / 1000 # V/pC/mm
            self.wake[:, 4] *= self.twiss['circumference'] * 1e-12 / 1000 # V/pC/mm
            self.wake[:, 5] *= self.twiss['circumference'] * 1e-12 / 1000 # V/pC/mm
        
    def load_wake_kicks(self):
        self.wake = np.genfromtxt(self.path_to_original_wake, delimiter="\t", dtype=np.float128)

    def weight_wake(self):
        self.wake[:, 0] *= 1 # time
        self.wake[:, 1] *= 1 # long
        self.wake[:, 2] *= self.smooth_beta_x / self.twiss['betx'][0] # Trans Dip
        self.wake[:, 3] *= self.smooth_beta_y / self.twiss['bety'][0] # Trans Dip
        self.wake[:, 4] *= self.smooth_beta_x / self.twiss['betx'][0] # Trans DET
        self.wake[:, 5] *= self.smooth_beta_y / self.twiss['betx'][0] # Trans DET
        # save the wake
        # import time
        # time.sleep(np.random.randint(10, 150))
        self.save_wake(self.wake)

    def save_wake(self, wake):
        # import time
        # while self.is_file_in_use(self.path_to_weighted_wake):   
        #     time.sleep(np.random.randint(1, 100))
        np.savetxt(self.path_to_weighted_wake, wake, delimiter="\t")
        # print("The Weighted wake is there")


    def creat_wake_element(self):
        n_slices_wake = 1000
        slicer_for_wake = UniformBinSlicer(n_slices=n_slices_wake, z_cuts=(-self.limit_z, self.limit_z))
        # waketable = WakeTable(self.path_to_weighted_wake, ['time', 'longitudinal', 'dipole_x', 'dipole_y'])
        waketable = WakeTable(self.path_to_weighted_wake, ['time', 'longitudinal', 'dipole_x', 'dipole_y', 'quadrupole_x', 'quadrupole_y'])
        self.wakefield = WakeField(slicer_for_wake, waketable)

        # Specity that the wakefield element needs to run on CPU and that lost
        # particles need to be hidden for this element (required by PyHEADTAIL)
        self.wakefield.needs_cpu = True
        self.wakefield.needs_hidden_lost_particles = True

    def use_wakefield(self):
        # unfreezing the line to add wake element
        self.line.discard_tracker()
        # insert element in the line
        self.line.insert_element(element=self.wakefield, name="wakefield", at_s=0)




class SynchrotronRadiation:
    def __init__(self, line, **kwargs):
        self._add_SR_PyHT = False
        self._add_SR_XS = False
        self.line = line
        self.tracker = line.tracker
        for att, val in kwargs.items():
            if val is not None:
                setattr(self, att, val)
    def __str__(self):
        return "This class simply add a synchrotron radiation module from PyHeadTail to the line at z=0"

    @classmethod
    def add_new_params(cls, **params):
        for att, val in params.items():
            if val is not None:
                setattr(cls, att, val)

    def add_SR_PyHT_to_line(self):
        self.SynchrotronRadiationLong = SynchrotronRadiationLongitudinal(
            eq_sig_dp=self.eq_sig_dp, damping_time_z_turns=self.damping_time_z_turns,
            E_loss_eV=self.E_loss)

        # SYNCHROTRON RADIATION TRANSVERSE
        self.SynchrotronRadiationTrans = SynchrotronRadiationTransverse(
            eq_emit_x=self.epsn_x, eq_emit_y=self.epsn_y,
            damping_time_x_turns=self.damping_time_x_turns,
            damping_time_y_turns=self.damping_time_y_turns,
            beta_x=self.twiss['betx'][-1],
            beta_y=self.twiss['bety'][-1])

        # TODO: ADD CPU to the SYNCH/ Check GPU
        # Required by PyHEADTAIL
        self.SynchrotronRadiationLong.needs_cpu = True
        self.SynchrotronRadiationLong.needs_hidden_lost_particles = True
        #
        self.SynchrotronRadiationTrans.needs_cpu = True
        self.SynchrotronRadiationTrans.needs_hidden_lost_particles = True

        # unfreeze, add elements, and freeze the line again
        self.line.discard_tracker()
        self.line.insert_element(element=self.SynchrotronRadiationLong, name="synch_long", at_s=0)
        self.line.insert_element(element=self.SynchrotronRadiationTrans, name="synch_trans", at_s=0)

    def add_SR_XS_to_line(self):
        #########################################
        # Enable built-in synchrotron radiation #
        #########################################
        # Adding synchrotron radiation from XSuite instead of PyHeadTail
        # we choose the `mean` mode in which the mean power loss is applied without
        # stochastic fluctuations (quantum excitation).
        # self.tracker.configure_radiation(model='mean')
        self.line.configure_radiation(model=self.model)


    @property
    def add_SR_PyHT(self):
        return self._add_SR_PyHT
    @add_SR_PyHT.setter
    def add_SR_PyHT(self, item):
        self._add_SR_PyHT = item
        if item:
            self.add_SR_PyHT_to_line()

    @property
    def add_SR_XS(self):
        return self._add_SR_XS
    @add_SR_XS.setter
    def add_SR_XS(self, item):
        self._add_SR_XS = item
        if item:
            self.add_SR_XS_to_line()



# class IBS:
#     def __init__(self, line, twiss, IBS_steps:int, mode:str = 'simple', ):
#         self.line = line
#         self.IBS_mode = mode
#         self.twiss = twiss
#         self.IBS_steps = IBS_steps
#         self._add_IBS = False

#     def __str__(self):
#         return "This class uses Negative IBS class developed at CERN"

#     def add_IBS_to_line(self):
#         self.Negative_IBS = NIBS(mode=self.IBS_mode, twiss=self.twiss, IBS_step=self.IBS_steps)
#         self.Negative_IBS.needs_cpu = True
#         self.Negative_IBS.needs_hidden_lost_particles = True
        

#         if not isinstance(self.line, tuple):
#             self.line.discard_tracker()
#         self.line.insert_element(element=self.Negative_IBS, name='IBS', at_s=0)

#     @property
#     def add_IBS(self):
#         return self._add_IBS
#     @add_IBS.setter
#     def add_IBS(self, item):
#         self._add_IBS = item
#         if item:
#             self.add_IBS_to_line()