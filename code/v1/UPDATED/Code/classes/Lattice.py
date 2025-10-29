from .Global_imports import Madx, os, xt, xp, m_e, json, np, xo

#######################################################
# Use cpymad to load the sequence and match the tunes #
#######################################################
class LATTICE:
    def __init__(self, seq_name: str, path:str, gamma:float, context:xo, RF_info:dict, qx:float=None, qy:float=None):
        self.seq_name = seq_name
        self.path = path
        self.context=context
        self._need_match = False
        self._is_JSon = False
        self._is_Seq = False
        self.line = None
        self.gamma=gamma
        self.qx = qx if qx else None
        self.qy = qy if qy else None
        self.RF_info = RF_info
        self._RF_ON = False

    def MADx_seq(self):
        self.madx = Madx()
        self.madx.call(self.path)
        self.madx.beam()
        self.madx.use(sequence=self.seq_name)
        self.madx.twiss()
        twiss_table = self.madx.table.twiss.dframe()
        summ_table = self.madx.table.summ.dframe()
        if self.need_match:
            self.tune_match()
        self.line = xt.Line.from_madx_sequence(self.madx.sequence[self.seq_name],
                                               deferred_expressions=True)
        self.line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1,
                                              gamma0=eval(f'self.madx.sequence.{self.seq_name}.beam.gamma'))
        self.line.build_tracker(_context=self.context)
        self.tracker = self.line.tracker


    def json_seq(self):
        try:
            print("XSuite reads line from json directly")
            self.line = xt.Line.from_json(self.path)
        except:
            print("XSuite Version is OLD. loading from dictionary")
            with open(self.path, 'r') as file:
                loaded_dct = json.load(file)
            self.line = xt.Line.from_dict(loaded_dct)

        # import particle parameters from input files.
        self.line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=self.gamma)
        # if self.RF_ON: # Auto cal from mode operation. for example inj.90
        #     for name in self.line.element_names:
        #         if 'cav' in name:
        #             print(name)
        #             self.turn_RF_on(name)
        self.line.build_tracker(_context=self.context)
        # self.tracker = self.line.build_tracker(_context=self.context)


    def turn_RF_on(self, cavity_name):
        self.line[cavity_name].voltage = self.RF_info['voltage']
        self.line[cavity_name].lag = self.RF_info['lag']
        self.line[cavity_name].frequency = self.RF_info['frequency']

    def tune_match(self):
        if self.qx and self.qy:
            self.madx.input("""select, flag=makethin, slice=1, thick=false;
                        makethin, sequence=sps, style=teapot, makedipedge=false;""")
            self.madx.use(self.seq_name)
            self.madx.exec(f"sps_match_tunes({self.qx},{self.qy});")
            self.madx.use()
            self.madx.twiss()

    def test(self):
        self.line = xt.Line(
            elements=[
                xt.Multipole(knl=np.array([1., 2., 3.])),
                xt.Drift(length=2.),
                xt.Cavity(frequency=400e9, voltage=1e6),
                xt.Multipole(knl=np.array([1., 2., 3.])),
                xt.Drift(length=2.),
            ],
            element_names=['m1', 'd1', 'c1', 'm2', 'c2']
        )

    @property
    def is_seq(self):
        return self._is_Seq
    @is_seq.setter
    def is_seq(self, item):
        if item:
            self.MADx_seq()
        self._is_Seq = True

    @property
    def is_json(self):
        return self._is_JSon
    @is_json.setter
    def is_json(self, item):
        if item:
            self.json_seq()
        self._is_JSon = True

    @property
    def need_match(self):
        return self._need_match
    @need_match.setter
    def need_match(self, item):
        self._need_match = item

    @property
    def test_line(self):
        return self._test_line
    @test_line.setter
    def test_line(self, item):
        if item:
            self.test()

    @property
    def RF_ON(self):
        return self._RF_ON
    @RF_ON.setter
    def RF_ON(self, item):
        self._RF_ON = item
        if item:
            self.line.unfreeze()
            for name in self.line.element_names:
                if 'cav' in name:
                    self.turn_RF_on(name)#.split(':')[0])
#             self.line.tracker = xt.Tracker(line= self.line, _context=self.context)
            self.line.build_tracker(_context=self.context)
            

