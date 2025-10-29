"""
@author Ali Rajabi
@date 21. February 2023
@IBS effect in transverse and longitudinal planes.
@copyright DESY
"""
from .Global_imports import NagaitsevIBS, np, Element, Printing

class NIBS(Element):
    def __init__(self, mode='kinetic', *args, **kwargs):
        self.mode = mode
        self.NegIBS = NagaitsevIBS()
        if kwargs:
            self.twiss = kwargs['twiss']
            self.IBS_step = kwargs['IBS_step']
        self.counter = 0
        # self.turn_by_turn = {nn: np.zeros((self.n_turns), dtype=float) for nn in {'eps_x', 'eps_y', 'sig_delta', 'bunchlength'}}

    # def recored_turn_by_turn(self):
    #     sig_x = np.std(self.particles.x[self.particles.state > 0])
    #     sig_y = np.std(self.particles.y[self.particles.state > 0])
    #     sig_delta = np.std(self.particles.delta[self.particles.state > 0])
    #     self.turn_by_turn['bl'][0] = np.std(self.particles.zeta[self.particles.state > 0])
    #     self.turn_by_turn['sig_delta'][0] = sig_delta
    #     self.turn_by_turn['eps_x'][0] = (sig_x ** 2 - (self.twiss['dx'][0] * sig_delta) ** 2) / self.twiss['betx'][0]
    #     self.turn_by_turn['eps_y'][0] = sig_y ** 2 / self.twiss['bety'][0]

    def track(self, bunch):
        self.NegIBS.set_beam_parameters(particles=bunch)
        self.NegIBS.set_optic_functions(self.twiss)

        # self.recored_turn_by_turn()
        self.counter += 1
        if not self.counter % self.IBS_step or self.counter == 1:
            if self.mode == 'kinetic':
                self.NegIBS.calculate_kinetic_coefficients(bunch)
            elif self.mode == 'simple':
                self.NegIBS.calculate_simple_kick(bunch)
            else:
                raise ValueError("The IBS mode is not defined")
        if self.mode == 'kinetic':
            self.NegIBS.apply_kinetic_kick(bunch)
        elif self.mode == 'simple':
            self.NegIBS.apply_simple_kick(bunch)



