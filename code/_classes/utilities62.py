'''
Author: Adnan Ghribi
Date: 2026-06-02
Description: This file contains utility functions for the FCCee collective effects simulation.

Version: v62 (v21 branch)
- Built on v61 (TMCI scan, transverse moments, MPI parallelization, checkpointing)
- Multi-scenario support: ramp / TMCI / interplay (scenario flag in run_simulation.py)
- Updated inputs: v26.1 lattice (heb_ring_z.json), full wake (heb_wake_total.csv)
- read_param() rewritten for new ALL_CAPS flat parameter table (breaking change from v61)
  - Old: inputs_tab['C']['value'], inputs_tab['Np'][mode]
  - New: p['CIRCUMFERENCE'], p['BUNCH_POPULATION_FILLING']  (p = d[mode])
  - chix/chiy not in table — placeholder 2.0, overridden by Twiss in _set_line_param
- Frozen BiGaussian space charge via xf.install_spacecharge_frozen (new in v62)
  - Only valid with origin='lattice'; num_spacecharge_interactions default=360
- Default optics file: heb_ring_z.json (v26.1 inner_side)
- Default wake file: heb_wake_total.csv (RW + bellows + BPMs + RF, all components)
'''

## Import the necessary packages
import pickle
import json, sys, os, warnings, random, string, shutil
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from functools import partial
import numpy as np
if not sys.warnoptions:
    warnings.simplefilter("ignore")
from tqdm import tqdm
import scipy.constants as cons
from scipy.special import ndtr
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xwakes as xw
import h5py
import nafflib as nl
from datetime import date
from time import time
import matplotlib.pyplot as plt
import xplt
xplt.apply_style()

from _classes import haissinski
from _classes.experiment_manager import input_record, site_roots, job_id, upstream_source
from _classes.ibs_kicks import make_kick
from _classes.map_chromatic import chromatic_frame
from _classes.map_dispersion import DispersionShift, to_betatron
from _classes.map_linear import SegmentLinear, segment_matrices
from _classes.quad_radiation import (QuadRadiationLoss, quad_sums,
                                     radiation_constant)
from _classes.wake_ranks import BunchDamper, sum_slices_over_ranks
from _classes.wake_table import COLUMNS as WAKE_COLUMNS, beta_avg, default_dz, read_wake_table
from mpi4py import MPI
# Initialize MPI
comm = MPI.COMM_WORLD
rank = comm.Get_rank()  # Rank of the current process
size = comm.Get_size()  # Total number of processes

# Largest difference allowed at start between the lattice Twiss and the parameter table
# (_check_table_vs_twiss): relative, absolute for the tunes. A gate against mismatched
# input files, not a physics level.
TABLE_TWISS_TOL = 1e-3
# Slicing of the thick lattice elements (tunes lowered: KNOWN_ISSUES 22)
SLICING = [
    xt.Strategy(slicing=xt.Teapot(2)),
    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend),
    xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),
    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),
]
# Arc quadrupole families of the V26 HEB lattice that match the tunes after slicing
# (KNOWN_ISSUES 22).
TUNE_KNOBS = ('k1f1', 'k1d1')
# Arc sextupole pairs of the V26 HEB lattice, each scaled by one factor to
# match Q' = 0 (--chromaticity 0) with their ratio kept.
CHROMA_PAIRS = {'chroma_f': ('k2f1', 'k2f2'), 'chroma_d': ('k2d1', 'k2d2')}
# Kick point: Hx below this fraction of the ring average (V23_PLAN.md step 3).
HX_FREE = 1e-3
# Transverse damper gain per turn (xwakes): px -> (1 - gain) px gives
# an amplitude damping time of -2 / ln(1 - gain) turns. 310 turns,
# set after the coupled-bunch studies (amplitude convention).
DAMPER_TURNS = 310
DAMPER_GAIN = 1 - np.exp(-2 / DAMPER_TURNS)
# Energies of the cycle where the map orbit terms take the lattice
# closed orbit, linear in between (V23_PLAN.md step 7, fix 3, N1).
ORBIT_NODES = 9

try:
    import cupy
    GPU_AVAILABLE = True
except ImportError:
    GPU_AVAILABLE = False
    
def dump_data(filename, output):
    with open(filename, 'w') as json_file:
        json.dump(output, json_file)

def _det_beam_matrix(sigma11, sigma12, sigma22):
    """Function which computes the determinant of the 2x2 beam matrix as defined
    in F.Loehl 2005
    Args:
        sigma11: cov(u,u)- disp(u)**2*cov(dp,dp)
        sigma12: cov(u,up) - disp(u)*disp(up)*cov(dp,dp)
    """
    return sigma11 * sigma22 - sigma12 * sigma12
        
def cov(a, b):
    r""" function which calculates the covariance 
    (not the covariance matrix!) of two data sets
    a and b using a shifted single pass algorithm
    definition: cov(a,b) = E[(A - E[A])*(B - E[B])]
    implementation: cov(a,b) = 1/(n-1)sum_{i=1}^n (a_i -<a>)*(b_i -<b>)
    a and b do not necessarily have to reference different data -> var
    shifts are for makeing the algorithm more stable against cancellation
    Args:
        a: numpy array, a.shape[0] defines n. n must be > 1
        b: numpy array, at least with length a.shape[0]

    ~ 3 times faster than cov() for n > 1e5 (timed using %timeit)
    Faster than np.cov() because it does not compute the whole cov matrix
    """
    n = a.shape[0]
    if n < 2:
        return 0.
    shift_a = a[0]
    shift_b = b[0]
    a_sum = 0.
    b_sum = 0.
    ab_sum = 0.
    for i in np.arange(n):
        a_sum += a[i] - shift_a
        b_sum += b[i] - shift_b
        ab_sum += (a[i] - shift_a) * (b[i] - shift_b)
    return (ab_sum - a_sum * b_sum / n) / (n - 1)

def emittance(u, up, dp):
        """ Cython function to calculate the effective (neglecting dispersion)
        emittance of datasets u and up, i.e. a coordinate-momentum pair.
        To calculate the emittance, one needs the mean values of quantities u and
        up.
        Args:
            u spatial coordinate array
            up momentum coordinate array
            dp momentum deviation array: (p-p_0)/p_0. If None, the effective
               emittance is computed instead (dispersion is set to 0)
        """
        covariance = cov
        sigma11 = 0.
        sigma12 = 0.
        sigma22 = 0.
        cov_u2 = covariance(u, u)
        cov_up2 = covariance(up, up)
        cov_u_up = covariance(up, u)

        term_u2_dp = 0.
        term_u_up_dp = 0.
        term_up2_dp = 0.

        if dp != None: #if not None, assign values to variables involving dp
            cov_dp2 = covariance(dp, dp)

            if cov_dp2 != 0:
                cov_u_dp = covariance(u, dp)
                cov_up_dp = covariance(up, dp)

                term_u2_dp = cov_u_dp * cov_u_dp / cov_dp2
                term_u_up_dp = cov_u_dp * cov_up_dp / cov_dp2
                term_up2_dp = cov_up_dp * cov_up_dp / cov_dp2

        sigma11 = cov_u2 - term_u2_dp
        sigma12 = cov_u_up - term_u_up_dp
        sigma22 = cov_up2 - term_up2_dp

        return np.sqrt(_det_beam_matrix(sigma11, sigma12, sigma22))

def check_monitor_memory(n_local, chunk_size, ranks_per_node):
    """Refuse a run whose turn-by-turn monitors cannot fit the node.

    xt.ParticlesMonitor stores every per-particle field of xt.Particles
    each turn, 240 B per particle-turn in xtrack 0.98 (KNOWN_ISSUES 43).
    Checked against the Slurm allocation (SLURM_MEM_PER_NODE, MB) when
    set, with 24 GiB for the rest of the job on the node (CC, 4 ranks:
    19 to 29 GB used beyond the monitors at 2.5e5 particles, 7.6 GB at
    1e6).
    """
    mem_mb = os.environ.get("SLURM_MEM_PER_NODE")
    if not mem_mb:
        return
    row = sum(t._size for t, _ in xt.Particles.per_particle_vars)
    need = n_local * chunk_size * row * ranks_per_node + 24 * 2**30
    have = int(mem_mb) * 2**20
    if need > have:
        raise MemoryError(
            f"monitors ({row} B per particle-turn, chunk {chunk_size}, "
            f"{n_local} particles x {ranks_per_node} ranks) plus 24 GiB need "
            f"{need / 2**30:.0f} GiB per node, {have / 2**30:.0f} GiB "
            f"allocated: raise --mem or lower --chunk_size (KNOWN_ISSUES 43)")

def wake_kick_points(s, n):
    """Indices of the n wake kick points in s, the element positions
    with the line end last: the first element at or after k C / n,
    k = 1 to n. With them the weight of each kick, the length since
    the previous point over C (KNOWN_ISSUES 46)."""
    idx = [int(i) for i in np.searchsorted(
        s[:-1], s[-1] * np.arange(1, n) / n)] + [len(s) - 1]
    if len(set(idx)) != n or idx[0] == 0:
        raise ValueError(f"wake_kicks {n}: two kick points at one element")
    return idx, np.diff(np.r_[0.0, s[idx]]) / s[-1]


def wake_tables(wake_df, local_df=None):
    """Wake tables by kick kind: False the table spread over the kick
    points, True the local one kicked once (the spread one is then the
    table minus the local one, on the same time grid)."""
    if local_df is None:
        return {False: wake_df}
    if not np.array_equal(local_df['time'], wake_df['time']):
        raise ValueError("local wake table: not on the time grid of the wake table")
    return {True: local_df, False: wake_df.assign(**{
        c: wake_df[c] - local_df[c] for c in WAKE_COLUMNS})}


def scaled_wake(table, scale):
    """The wake table with its columns (longitudinal, dipole_x,
    dipole_y) times scale."""
    return table.assign(**{c: table[c] * f for c, f in zip(WAKE_COLUMNS, scale)})


def map_cut_indices(line, kick, user_cuts, wake_points=()):
    """Element indices where the map is cut: the line start, the kick
    point, around the cavities (one segment holds them alone), the
    user cuts (names joined by ':') and the wake kick points. The map
    then starts, kicks, and applies the RF where the lattice does."""
    names = list(line.element_names)
    cav = [i for i, e in enumerate(line.elements) if isinstance(e, xt.Cavity)]
    idx = {0, kick, cav[0], cav[-1] + 1, *wake_points}
    if user_cuts:
        idx |= {names.index(n) for n in user_cuts.split(':')}
    idx.discard(len(names))
    return sorted(idx)


def segment_chromaticity(line, idx, delta_co):
    """Cut indices (line end appended); the segment chromatic phase
    d mu / d delta, d2 mu / d delta2 [tune units] at the closed-orbit
    delta delta_co of each segment exit, shape (2, segments); d zeta /
    d delta [m] at the cuts at delta 0. Quartic fits of 4d twiss at
    delta0 in 5e-4 steps over +-2e-3 about each delta_co (about 0 for
    d zeta). Last, per cut, beta_x, alpha_x, beta_y, alpha_y as
    quartics in delta over the whole scan (increasing powers), for
    ChromaticFrame.

    The map optics at the cuts do not follow delta, so d mu / d delta
    takes (A_exit - A_entry) / 4 pi, A the Montague function
    d alpha / d delta - alpha (d beta / d delta) / beta at each cut and
    its closed-orbit delta: the first-order tune is then right when
    delta changes within the turn (wake loss, RF). The terms cancel
    over the turn: Q' is unchanged."""
    names = list(line.element_names)
    idx = list(idx) + [len(names)]
    n = int(np.ceil((2e-3 + np.abs(delta_co).max()) / 5e-4 - 1e-9))
    deltas = 5e-4 * np.arange(-n, n + 1)
    tws = [line.twiss4d(delta0=d) for d in deltas]
    mu = np.diff([[t.mux[idx], t.muy[idx]] for t in tws], axis=2)
    ab = np.array([[t.alfx[idx], t.alfy[idx], t.betx[idx], t.bety[idx]]
                   for t in tws])
    # Closed orbit: delta at the line start is the one at its end
    a = np.zeros((2, len(idx)))
    for i, d in enumerate(np.r_[delta_co[-1], delta_co]):
        near = np.abs(deltas - d) <= 2e-3 + 1e-12
        fit = np.polyfit(deltas[near] - d, ab[near, :, i], 4)
        a[:, i] = fit[-2, :2] - fit[-1, :2] * fit[-2, 2:] / fit[-1, 2:]
    dmu1, dmu2 = np.zeros((2, 2, len(delta_co)))
    for k, d in enumerate(delta_co):
        near = np.abs(deltas - d) <= 2e-3 + 1e-12
        fit = np.polyfit(deltas[near] - d, mu[near, :, k], 4)
        dmu1[:, k] = fit[-2] + (a[:, k + 1] - a[:, k]) / (4 * np.pi)
        dmu2[:, k] = 2 * fit[-3]
    near = np.abs(deltas) <= 2e-3 + 1e-12
    dzeta = np.polyfit(deltas[near], np.array(
        [t.zeta[idx] for t, k in zip(tws, near) if k]), 4)[-2]
    frames = [np.polyfit(deltas, ab[:, [2, 0, 3, 1], i], 4)[::-1].T
              for i in range(len(idx))]
    return idx, dmu1, dmu2, dzeta, frames


def segment_diffusion(ebe, tw, idx):
    """Quantum diffusion of the lattice over each segment between the
    cuts idx (line end included), as a covariance at the segment exit:
    the sum over its elements of R D R^T, R the element-to-exit matrix
    with mean radiation (from ebe, the element-by-element matrices on
    the closed orbit), D the excitation of the element, as xtrack
    twiss (n_dot_delta_kick_sq_ave dl / c) on the kick u = (0, px, 0,
    py, 0, 1) / (1, 1 + delta, ...): a photon keeps the direction, so
    px and py scale with the momentum (synrad_spectrum.h). u averaged
    over the element ends. Needs tw, the 6d twiss with mean radiation
    and eneloss_and_damping, of the line with mean radiation."""
    sr = xt.twiss._extract_sr_distribution_properties(tw)
    d2 = sr['n_dot_delta_kick_sq_ave'][:-1] * sr['dl_radiation'][:-1] / cons.c
    u = np.zeros((len(tw.s), 6))
    u[:, 1] = tw.kin_px / (1 + tw.delta)
    u[:, 3] = tw.kin_py / (1 + tw.delta)
    u[:, 5] = 1
    out = []
    for a, b in zip(idx[:-1], idx[1:]):
        i = a + np.flatnonzero(d2[a:b] > 0)
        m = ebe[b] @ np.linalg.inv(ebe[i])
        q = np.zeros((6, 6))
        for ends in (u[i], u[i + 1]):
            v = np.einsum('nij,nj->ni', m, ends)
            q += 0.5 * (v.T * d2[i]) @ v
        out.append(q)
    return out


def betatron_frame(betx, alfx, bety, alfy):
    """Betatron coordinates (x, px, y, py, zeta, pzeta) from their
    normal form with the Twiss parameters; zeta, pzeta unchanged."""
    a = np.eye(6)
    for p, (b, al) in enumerate(((betx, alfx), (bety, alfy))):
        a[2 * p:2 * p + 2, 2 * p:2 * p + 2] = [
            [np.sqrt(b), 0], [-al / np.sqrt(b), 1 / np.sqrt(b)]]
    return a


def sqrt_psd(c):
    """Symmetric square root of positive semi-definite matrices c
    [..., n, n]: continuous in c, unlike the SVD root."""
    w, v = np.linalg.eigh(c)
    return (v * np.sqrt(np.clip(w, 0, None))[..., None, :]) @ np.swapaxes(v, -1, -2)


def segment_orbit(tw, a, b, eta, slippage_length):
    """Closed-orbit terms of the map segment from element a to b, from
    the 6d twiss with mean radiation tw: 'ptau_co' at the exit and the
    'zeta_shift' (see map_segments)."""
    return {
        'ptau_co': tw.ptau[b],
        'zeta_shift': (tw.zeta[b] - tw.zeta[a] + eta * slippage_length
                       * (tw.delta[a] + tw.delta[b]) / 2),
    }


def map_segments(line, tw, idx, dmu1, dmu2, dzeta, diffusion, dispersion):
    """LineSegmentMap parameters between the cuts idx, from the 6d twiss
    with mean radiation tw and segment_chromaticity.

    'share' is the segment energy loss on the closed orbit over U0; it
    scales the ring damping, excitation and amplitude detuning. The one
    segment holding the cavities, and nothing else, carries the RF.
    'slippage_length' gives each segment the slip of the lattice there
    (zeta -= eta slippage_length delta, eta of the ring): the slip is
    not spread with the length where straights have no dispersion.
    'ptau_co' is the lattice closed-orbit ptau at the segment exit, the
    centre the map damps about; 'zeta_shift' the lattice closed-orbit
    zeta advance the linear slip misses (taper, delta_co curvature).
    'diffusion' is the lattice quantum diffusion over the segment at
    its exit (segment_diffusion), 'W_exit' the lattice W matrix at the
    exit (the vertical mode of the coupling source). 'quad_rad' holds
    the segment S_x, S_y, S_D of quad_radiation."""
    gamma0 = tw.particle_on_co.gamma0[0]
    eta = tw.momentum_compaction_factor - 1 / gamma0**2
    cav = [i for i, e in enumerate(line.elements) if isinstance(e, xt.Cavity)]
    rf_seg = set(np.searchsorted(idx, cav, side='right') - 1)
    if len(rf_seg) != 1:
        raise ValueError("map_cuts: all cavities must lie in one segment")
    d = 1 if dispersion else 0
    qx, qy, qd, i2 = quad_sums(line, tw)
    u0 = radiation_constant(tw.particle_on_co) * i2
    print(f'   Quadrupole radiation: K I2 {u0:.6e} eV, twiss energy loss '
          f'{tw.eneloss_turn:.6e} eV ({u0 / tw.eneloss_turn - 1:+.2e})')
    segs = []
    for k, (a, b) in enumerate(zip(idx[:-1], idx[1:])):
        # The 6d phase holds the chromatic shift at the closed-orbit
        # delta dco already: the delta polynomial is centred there
        dco = tw.delta[b]
        dnq = [[mu - q1 * dco + q2 * dco**2 / 2, q1 - q2 * dco, q2]
               for mu, q1, q2 in zip((tw.mux[b] - tw.mux[a],
                                      tw.muy[b] - tw.muy[a]),
                                     dmu1[:, k], dmu2[:, k])]
        segs.append({
            'length': tw.s[b] - tw.s[a],
            'rf': k in rf_seg,
            'dnqx': dnq[0],
            'dnqy': dnq[1],
            **{f: [tw[f][a], tw[f][b]] for f in ('betx', 'bety', 'alfx', 'alfy')},
            **{f: [d * tw[f][a], d * tw[f][b]] for f in ('dx', 'dpx', 'dy', 'dpy')},
            'de': (tw.ptau[b] - tw.ptau[a]) * tw.particle_on_co.p0c[0],
            'slippage_length': -(dzeta[k + 1] - dzeta[k]) / eta,
            'diffusion': diffusion[k].copy(),
            'W_exit': np.array(tw.W_matrix[b]),
            'quad_rad': [qx[a:b].sum(), qy[a:b].sum(), d * qd[a:b].sum()],
        })
        if not dispersion:
            # Transverse and longitudinal modes uncoupled, as the map optics
            for m in (segs[-1]['W_exit'], segs[-1]['diffusion']):
                m[:4, 4:] = m[4:, :4] = 0
        segs[-1].update(segment_orbit(
            tw, a, b, eta, segs[-1]['slippage_length']))
    loss_out = -sum(s['de'] for s in segs if not s['rf'])
    for s, a, b in zip(segs, idx[:-1], idx[1:]):
        s['share'] = (tw.eneloss_turn - loss_out if s['rf'] else -s['de']) / tw.eneloss_turn
        if s['share'] < 0:
            # A segment without radiation: its closed-orbit energy is
            # constant to the rounding of ptau (order 1 in p0c units)
            if s['de'] > 4 * np.finfo(float).eps * tw.particle_on_co.p0c[0]:
                raise ValueError(
                    f"map segment {tw.name[a]} to {tw.name[b]} (s {tw.s[a]:.3f} to "
                    f"{tw.s[b]:.3f} m) gains {s['de']:.3e} eV on the closed orbit: "
                    f"no damping share for it")
            s['share'] = 0.0
    return segs


def make_unique(filename):
    '''
    Function to make a unique filename by adding a random string to the filename
    '''
    make_unique = lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
    new_name = make_unique(filename)
    return new_name

# Wrapper to measure execution time
def timeit(method):
    def timed(*args, **kwargs):
        start_time = time()
        result = method(*args, **kwargs)
        end_time = time()
        print(f"Execution time for {method.__name__}: {end_time - start_time:.4f} seconds")
        return result
    return timed

class beam_param:
    """
    Class to define the beam parameters from input file
    """
    
    #@timeit
    def __init__(self, mode, param_file=None, energy_point='injection', **kw):
        if mode == None:
            print('No mode entered -> default = z')
            mode = 'z'
        self.filename(param_file)
        self.read_param(mode, energy_point)
        self.set_param()
    
    #@timeit
    def filename(self, param_file=None):
        """Parameter table JSON; the xlsx only with the default table."""
        input_dir = '_inputs/'
        self.filename = param_file or input_dir + 'Booster_parameter_table.json'
        self.xlsx_filename = '' if param_file else input_dir + 'Booster_parameter_table.xlsx'

    @staticmethod
    def _unit_to_si(val, unit_str):
        """Convert *val* from the xlsx unit to SI.  Returns (si_value, applied_factor)."""
        if val is None:
            return None, 1.0
        # Numeric unit column means a plain scale factor (e.g. I2 column shows 0.0001)
        try:
            factor = float(unit_str)
            return val * factor, factor
        except (TypeError, ValueError):
            pass
        unit_map = {
            'km': 1e3,   'm': 1.0,    'mm': 1e-3,   'µm': 1e-6,  'nm': 1e-9,  'pm': 1e-12,
            'GeV': 1e9,  'MeV': 1e6,  'keV': 1e3,   'eV': 1.0,
            'MHz': 1e6,  'kHz': 1e3,  'Hz': 1.0,
            'MV': 1e6,   'kV': 1e3,   'V': 1.0,
            's': 1.0,    'ms': 1e-3,
            'A': 1.0,    'mA': 1e-3,
            'C': 1.0,    'nC': 1e-9,  'pC': 1e-12,
            '%': 1e-2,
            'µrad': 1e-6, 'mrad': 1e-3, 'rad': 1.0,
            'kJ': 1e3,   'J': 1.0,
            'Tm': 1.0,   'T': 1.0,
            '-': 1.0,    '': 1.0,
            'degree': 1.0,
        }
        factor = unit_map.get(str(unit_str).strip(), 1.0)
        return val * factor, factor

    def _load_xlsx_params(self, mode):
        """Read Booster_parameter_table.xlsx and return {keyword: si_value} for *mode*.

        Uses the 'Keyword' and 'Unit' columns to convert to SI automatically.
        Only rows with a non-empty Keyword cell are included.
        Returns an empty dict if the file is absent or unreadable.
        """
        if not os.path.exists(self.xlsx_filename):
            return {}
        try:
            import openpyxl
            wb = openpyxl.load_workbook(self.xlsx_filename, data_only=True)
        except Exception:
            return {}

        # Header layout: Keyword(0) | Parameter(1) | Unit(2) | Z(3) | W(4) | ZH(5) | ttbar(6)
        mode_col = {'z': 3, 'w': 4, 'h': 5, 't': 6}  # 0-based column index
        col_idx = mode_col[mode]

        result = {}
        for sheet in wb.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                continue
            header = rows[0]
            if str(header[0] or '').strip().lower() != 'keyword':
                continue
            # This is the parameter table sheet
            for row in rows[1:]:
                kw   = row[0]
                unit = row[2] if len(row) > 2 else None
                val  = row[col_idx] if len(row) > col_idx else None
                if not kw or not str(kw).strip():
                    continue
                if val is None:
                    continue
                try:
                    si_val, _ = self._unit_to_si(float(val), str(unit or '').strip())
                    result[str(kw).strip()] = si_val
                except (TypeError, ValueError):
                    pass
            break  # first matching sheet is enough
        return result

    #@timeit
    def read_param(self, mode, energy_point='injection'):
        """Load beam parameters.

        Beam-physics injection inputs (emittances, bunch length, population, energy) are
        read from the xlsx with automatic unit conversion — the xlsx Keyword/Unit columns
        are the canonical source for these values.  Lattice-computed quantities (I2/I3/I5,
        tunes, alpha, damping times, Vrf, Qs) are read from the JSON which tracks the
        current lattice version (V26.1_LCC) and may differ from the xlsx (V24.1_FODO).
        """
        # Step 1: Check JSON exists
        if not os.path.exists(self.filename):
            raise RuntimeError(f"❌ Beam parameter file not found: {self.filename}\n   "
                             f"Please ensure the parameter file is in the _inputs directory")

        # Step 2: Load JSON
        try:
            with open(self.filename, 'r') as f:
                d = json.load(f)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"❌ Invalid JSON format in parameter file: {self.filename}\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to load parameter file: {self.filename}\n   Error: {e}") from e

        # Step 3: Load xlsx (beam-physics inputs with units) — empty dict if xlsx absent
        xl = self._load_xlsx_params(mode)
        xl_src = 'xlsx' if xl else 'json-fallback'
        self.xl_src = xl_src   # input_files() records the xlsx only when it was read

        # Step 4: Extract parameters
        try:
            p = d[mode]

            # --- Circumference & beam composition (same in both sources) ---
            self.C      = p['CIRCUMFERENCE']                          # m  (V26.1 lattice)
            self.Nb     = p['NUMBER_BUNCHES']

            # --- Beam-physics injection inputs: xlsx (unit-safe) or JSON fallback ---
            if xl:
                self.Np     = xl['BUNCH_POPULATION_FILLING']          # particles
                self.Etot   = xl['ENERGY_INJECTION']                  # eV  (xlsx GeV → ×1e9)
                self.epsnx  = xl['NORM_EMITTANCE_X_INJECTION']        # m   (xlsx µm  → ×1e-6)
                self.epsny  = xl['NORM_EMITTANCE_Y_INJECTION']        # m   (xlsx µm  → ×1e-6)
                self.sigmaz = xl['BUNCH_LENGTH_INJECTION']            # m   (xlsx mm  → ×1e-3)
                self.sigmae = xl.get('ENERGY_SPREAD_INJECTION', p['ENERGY_SPREAD_INJECTION'])
            else:
                self.Np     = p['BUNCH_POPULATION_FILLING']
                self.Etot   = p['ENERGY_INJECTION']                   # eV
                self.epsnx  = p['NORM_EMITTANCE_X_INJECTION'] * 1e-6  # µm → m (JSON has no unit)
                self.epsny  = p['NORM_EMITTANCE_Y_INJECTION'] * 1e-6  # µm → m
                self.sigmaz = p['BUNCH_LENGTH_INJECTION']             # m
                self.sigmae = p['ENERGY_SPREAD_INJECTION']

            # --- Run at the extraction energy: JSON values of the table. The
            # table NORM_EMITTANCE_*_EXTRACTION are not normalised emittances
            # (KNOWN_ISSUES 21): start at the table equilibrium. ---
            pt = energy_point.upper()
            if pt == 'EXTRACTION':
                self.Etot   = p['ENERGY_EXTRACTION']                  # eV
                self.sigmaz = p['BUNCH_LENGTH_EXTRACTION']            # m
                self.sigmae = p['ENERGY_SPREAD_EXTRACTION']
                gamma = self.Etot / 510998.9499961642
                self.epsnx  = p['EQ_EMITTANCE_X_EXTRACTION'] * gamma  # m
                self.epsny  = p['EQ_EMITTANCE_Y_EXTRACTION'] * gamma  # m

            # --- Extraction energy (JSON only — lattice version specific) ---
            self.E_ext  = p['ENERGY_EXTRACTION']                      # eV
            self.eq_emit_x_ext = p['EQ_EMITTANCE_X_EXTRACTION']       # m, checked against Twiss

            # --- Tunes & optics — JSON (V26.1 lattice) ---
            self.Qx     = p['QX']
            self.Qy     = p['QY']
            # chix/chiy not in parameter table — placeholder, overridden by Twiss in _set_line_param
            self.chix   = 2.0
            self.chiy   = 2.0
            self.alpha  = p['ALPHA_P']                                # momentum compaction (V26.1)
            self.I2     = p['I2']
            self.I3     = p['I3']
            self.I5     = p['I5']
            self.I6     = 0

            # --- RF & synchrotron — JSON (V26.1 lattice) ---
            self.dpt    = p[f'RF_ENERGY_ACCEPTANCE_{pt}']
            self.damp_xy = p[f'DAMPING_TIME_X_{pt}']                  # s
            self.damp_s  = p[f'DAMPING_TIME_LONG_{pt}']               # s
            self.freq   = p['RF_FREQUENCY']                           # Hz
            self.Vtot   = p[f'RF_VOLTAGE_{pt}']                       # V
            self.Qs     = p[f'QS_{pt}']
            self.coupling = p['COUPLING']                             # emit_y,eq / emit_x,eq
            # Magnets scaled to the local energy (toy ring: its sawtooth
            # orbit otherwise drives Jx below zero); absent = untapered
            self.taper = bool(p.get('TAPER', 0))

            # --- Physical constants / placeholders ---
            self.Cq     = 3.8319e-13
            self.Cgamma = 8.846e-05
            self.Erest  = 510998.9499961642                           # rest energy [eV]
            self.Egain  = 0
            self.phi_s  = 0.0  # computed in set_param() after U0 is known

        except KeyError as e:
            raise RuntimeError(f"❌ Missing required parameter in {self.filename}\n   "
                             f"Key not found: {e}\n   "
                             f"Mode: '{mode}'") from e
        except (TypeError, ValueError) as e:
            raise RuntimeError(f"❌ Invalid parameter value in {self.filename}\n   Error: {e}") from e

        if rank == 0:
            print(f"   beam_param: injection inputs from {xl_src} | lattice params from json (V26.1)")
    
    #@timeit
    def set_param(self):
        self.lambdaRF = cons.c/self.freq # RF wavelength
        self.frev = cons.c/self.C # revolution frequency
        self.h = self.freq/self.frev # Schottky number
        self.U0 = self.Cgamma*(self.Etot*1e-9)**4/2/np.pi*self.I2*1e9 # Synchrotron energy loss per turn
        self.phi_s = np.arcsin(min(self.U0 / self.Vtot, 1.0))  # synchronous phase at injection [rad]
        self.gamma = self.Etot / self.Erest
        self.sig_e_eq = np.sqrt(self.Cq*self.gamma**2*self.I3/(2*self.I2))#*(self.Etot*1e-9)**2)
        self.emit_eq = self.Cq * self.gamma**2 * self.I5 / self.I2 # geometrical equilibrium emittance
        self.epsnx_eq = self.emit_eq * self.gamma # normalized equilibrium emittance X
        self.epsny_eq = self.epsnx_eq * self.coupling # normalized equilibrium emittance Y
        self.eta = 1/self.gamma**2-self.alpha # momentum compaction

class _collective_():
    '''
    Class for tracking with collective effects

    Usage with context manager (RECOMMENDED):
    _inputs = {
        'n_turns' : n_turns, # number of turns
        'n_macroparticles' : n_macroparticles,
        'mode' : 'z', # mode of operation
        'ibs' : ibs, # boolean
        'wake' : wake, # boolean
        'detuning' : detuning, # boolean
        'dispersion' : dispersion, # boolean
        'origin' : origin, # can be "map" or "lattice"
        'kernel': kernel, # kernel to be used, can be 'cpu' or 'gpu' or 'omp'
        'comp' : 'bench',
        'space_charge' : True,
    }

    # Use context manager to ensure proper cleanup
    with _collective_(_inputs=_inputs) as func:
        func.track()  # Tracking is now separate from initialization

    # HDF5 file is automatically closed even if errors occur
    '''

    def __init__(self, _inputs=None, **kw):
        """Initialize the _collective_ class. Use as context manager for automatic cleanup."""
        self._inputs = _inputs
        self.output_data = None
        self.ibs_kick = None
        self._is_initialized = False
        self.rank = rank#0
        self.size = size#1

    def __enter__(self):
        """Context manager entry - initialize everything."""
        try:
            self._initialize()
            self._is_initialized = True
            return self
        except Exception as e:
            # Cleanup on initialization failure
            self._cleanup()
            raise RuntimeError(f"Failed to initialize _collective_: {e}") from e

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - always cleanup, even on errors."""
        self._cleanup()
        return False  # Don't suppress exceptions

    def _cleanup(self):
        """Ensure all resources are properly released."""
        if self.output_data is not None:
            try:
                self.output_data.close()
                if self.rank == 0:
                    print(f"[Rank {self.rank}] HDF5 file closed successfully")
            except Exception as e:
                if self.rank == 0:
                    print(f"⚠️ Error closing HDF5: {e}")
            finally:
                self.output_data = None

    #@timeit
    def _initialize(self):
        """Main initialization logic (replaces old __init__)."""
        if self.rank == 0:
            print('== loading inputs ==\n')
        if self._inputs is not None:
            for key, value in self._inputs.items():
                setattr(self, key, value)
        else:
            raise ValueError('Input parameters are missing')
        # One seed per run and rank, before any draw: the per-particle RNG of xtrack
        # (np.random.randint at first tracking) uses numpy's global generator.
        self.seed = getattr(self, 'seed', None)
        if self.seed is not None:
            np.random.seed(np.random.SeedSequence([self.seed, self.rank]).generate_state(1)[0])

        self._set_defaults()
        if self.rank == 0:
            print('== validating inputs ==\n')
        self._validate_inputs()  # Validate inputs before creating resources
        self._set_path()  # Initialize paths and HDF5 file before setting parameters
        if self.rank == 0:
            print('\n== setting parameters ==')
        self._set_params()
        if self.rank == 0:
            print('\n== setting line ==\n')
        self._set_line_param()
        if self.rank == 0:
            print('\n== calculating one turn map ==')
        self._set_map()
        if self.ramp:
            if self.rank == 0:
                print('\n== setting energy ramp ==')
            self._set_ramp()
        # Space charge must be installed BEFORE wake/damper/IBS are appended to the line.
        # install_spacecharge_frozen calls line.twiss() internally, which copies all
        # line elements — WakeFromTable/IBSKick do not support .copy() and would cause failure.
        if self.space_charge:
            if self.rank == 0:
                print('\n== setting space charge ==\n')
            self._set_space_charge()
        if self.rank == 0:
            print('\n== creating bunch ==')
        self._set_bunch()
        if self.rank == 0:
            print('\n== setting wake ==')
        self._set_wake()
        if self.transverse_damper:
            if self.rank == 0:
                print('\n== setting transverse damper ==')
            self._set_transverse_damper()
        if self.rank == 0:
            print('\n== setting radiation ==\n')
        self._set_radiation()
        if self.rank == 0:
            print('\n== setting IBS ==\n')
        self._set_ibs()
        if self.origin == 'lattice' and self.coupling_noise_ampl_py > 0:
            self._set_coupling_noise()
        if self.rank == 0:
            print('\n== Initialization complete ==\n')

    def track(self):
        """
        Public method to run tracking. Should be called after initialization.
        Use within context manager to ensure proper cleanup.
        """
        if not self._is_initialized:
            raise RuntimeError("Cannot track: simulation not initialized. Use context manager: with _collective_(...) as func:")
        print("--- Acceleration Check ---")
        print(f"Target Kernel: {self.kernel}")
        print(f"Active Context: {self.line._context}")
        if hasattr(self.line._context, 'device'):
            print(f"GPU Device detected: {self.line._context.device}")
        print("--------------------------")
        print('== tracking ==\n')
        self._track()

    def _validate_inputs(self):
        """
        Validate all input parameters before starting simulation.
        Raises ValueError if any parameter is invalid.
        """
        errors = []

        # Required parameters
        required = ['n_macroparticles', 'n_turns', 'mode']
        for param in required:
            if not hasattr(self, param):
                errors.append(f"Missing required parameter: '{param}'")

        # Validate n_macroparticles
        if hasattr(self, 'n_macroparticles'):
            if not isinstance(self.n_macroparticles, (int, float)) or self.n_macroparticles <= 0:
                errors.append(f"n_macroparticles must be positive number, got {self.n_macroparticles}")

        # Validate n_turns
        if hasattr(self, 'n_turns'):
            if not isinstance(self.n_turns, (int, float)) or self.n_turns <= 0:
                errors.append(f"n_turns must be positive number, got {self.n_turns}")

        # Validate mode
        if hasattr(self, 'mode'):
            valid_modes = ['z', 'w', 'h', 't', 'toy']
            if self.mode not in valid_modes:
                errors.append(f"mode must be one of {valid_modes}, got '{self.mode}'")

        # Validate kernel
        if hasattr(self, 'kernel'):
            valid_kernels = ['cpu', 'gpu', 'omp']
            if self.kernel not in valid_kernels:
                errors.append(f"kernel must be one of {valid_kernels}, got '{self.kernel}'")
            if self.kernel == 'gpu' and not GPU_AVAILABLE:
                errors.append("kernel='gpu' requested but CuPy not available")

        # Validate origin
        if hasattr(self, 'origin'):
            valid_origins = ['map', 'lattice']
            if self.origin not in valid_origins:
                errors.append(f"origin must be one of {valid_origins}, got '{self.origin}'")

        # Space charge requires lattice origin — SC elements live on the full lattice,
        # not on the one-turn map (LineSegmentMap has no position information for
        # distributing SC kicks around the ring)
        if getattr(self, 'space_charge', False) and getattr(self, 'origin', None) == 'map':
            errors.append("space_charge=True requires origin='lattice' — "
                          "frozen SC elements need the full ring to distribute kicks; "
                          "LineSegmentMap is incompatible")

        if getattr(self, 'map_cuts', None) and getattr(self, 'origin', None) != 'map':
            errors.append("map_cuts requires origin='map'")
        if getattr(self, 'wake_kicks', 1) < 1:
            errors.append("wake_kicks must be 1 or more")
        local = getattr(self, 'wake_local', None)
        if local and not getattr(self, 'wake', False):
            errors.append("wake_local requires wake=True")
        if local and not os.path.exists(local):
            errors.append(f"Local wake file not found: {local}")
        if getattr(self, 'ramp', False) and getattr(self, 'energy_point', 'injection') != 'injection':
            errors.append("a ramp starts at injection: energy_point must be 'injection'")

        # Validate bunch type
        if hasattr(self, 'bunch'):
            valid_bunch = ['matched', 'unmatched', 'equilibrium']
            if self.bunch not in valid_bunch:
                errors.append(f"bunch must be one of {valid_bunch}, got '{self.bunch}'")
            if self.bunch == 'equilibrium' and getattr(self, 'origin', None) != 'map':
                errors.append("bunch 'equilibrium' needs origin='map' (one-turn RF model)")


        # Validate file paths if provided
        if hasattr(self, 'optics_file'):
            if not os.path.exists(self.optics_file):
                errors.append(f"Optics file not found: {self.optics_file}")

        if hasattr(self, 'wake') and self.wake and hasattr(self, 'wakefile'):
            if not os.path.exists(self.wakefile):
                errors.append(f"Wake file not found: {self.wakefile}")

        # Report all errors
        if errors:
            error_msg = "Input validation failed:\n" + "\n".join(f"  ❌ {e}" for e in errors)
            raise ValueError(error_msg)
        if self.rank == 0:
            print("✓ Input validation passed")

    def _check_input_versions(self):
        """Stop unless the parameter table and the lattice come from the same upstream repository
        and branch (_inputs/provenance.json): the table values belong to one lattice version."""
        files = {r: p for r, p in self.input_files().items() if r in ('params', 'params_xlsx', 'lattice')}
        src = {r: upstream_source(p) for r, p in files.items()}
        missing = [files[r] for r, e in src.items() if e is None]
        if missing:
            raise RuntimeError(f"❌ No upstream entry in _inputs/provenance.json for {missing}")
        versions = {r: (e['repo'], e['branch']) for r, e in src.items()}
        if len(set(versions.values())) > 1:
            raise RuntimeError(f"❌ Parameter table and lattice from different versions: {versions}")
        if self.rank == 0:
            print(f"   Inputs from {versions['lattice'][0]} @ {versions['lattice'][1]}")

    def input_files(self):
        """Input files this run reads, by role (valid once _set_params has run)."""
        files = {'params': self.param.filename, 'lattice': self.optics_file}
        if getattr(self.param, 'xl_src', None) == 'xlsx':
            files['params_xlsx'] = self.param.xlsx_filename
        if self.wake:
            files['wake'] = self.wakefile
            if self.wake_local:
                files['wake_local'] = self.wake_local
        if self.ramp:
            files['ramp'] = self.ramp_file
        return files

    #@timeit
    def _set_defaults(self):
        # Only set defaults if not already provided by user
        if not hasattr(self, 'input_dir'):
            self.input_dir = '_inputs/'
        if getattr(self, 'optics_file', None) is None:
            self.optics_file = self.input_dir + 'heb_ring_z_v261.json' # v26.1 lattice
        if not hasattr(self, 'param_file'):
            self.param_file = None
        if getattr(self, 'energy_point', None) is None:
            self.energy_point = 'injection'
        if not hasattr(self, 'mass'):
            self.mass = xp.ELECTRON_MASS_EV # mass of the particle
        if not hasattr(self, 'q0'):
            self.q0 = -1 # charge of the particle
        if not hasattr(self, 'wakefile') or self.wakefile is None:
            self.wakefile = self.input_dir + 'heb_wake_total.csv' # full wake (all components)
        if not hasattr(self, 'ramp_file'):
            self.ramp_file = None
        if not hasattr(self, 'output_xsuite_file'):
            self.output_xsuite_file = self.input_dir + 'xsuite_inputs.json' # output file for xsuite inputs
        # slicing parameters
        if not hasattr(self, 'wake_dz'):
            self.wake_dz = None   # slice width [m]; None: from the wake table (default_dz)
        if not hasattr(self, 'wake_window'):
            self.wake_window = 20.0   # half-width of the slicing window, in sigma_z of the matched bunch
        if not hasattr(self, 'wake_columns'):
            self.wake_columns = 'all'
        if not hasattr(self, 'wake_kicks'):
            self.wake_kicks = 1   # wake kick points per turn, C / n apart (KNOWN_ISSUES 46)
        if not hasattr(self, 'wake_local'):
            self.wake_local = None   # table of the components kicked once, at the cavities
        if not hasattr(self, 'detuning_cross'):
            self.detuning_cross = True   # False: det_xy, det_yx of the map set to zero
        if not hasattr(self, 'chunk_size'):
            # turns per tracking chunk (CLI/env: --chunk_size). Window [100,128]:
            #  - FLOOR ~100: with compute_tunes=True the NAFF tune is taken over each
            #    chunk, so the chunk must span enough turns to resolve a tune (10 is
            #    meaningless). 100 is the smallest tune-compatible value.
            #  - CEILING ~128: the turn-by-turn monitor stores ~38 particle fields
            #    (~288 B per particle-turn) = ~7.2 GB/rank at chunk=100, 250k part/rank
            #    (~29 GB/node + ~7 GB baseline ~= 35 GB). chunk=200 -> ~58 GB monitor
            #    -> OOM on a 64 GB node. Also keeps H5/accumulator churn ~10x lower
            #    than chunk=10.
            self.chunk_size = 100
        if hasattr(self, 'n_turns'):  # Only set if n_turns is available
            if not hasattr(self, 'n_chunk'):
                self.n_chunk = int(np.ceil(self.n_turns / self.chunk_size))
        # IBS parameters
        if not hasattr(self, 'n_slices_ibs'):
            self.n_slices_ibs = 50
        if not hasattr(self, 'ibs_formalism'):
            self.ibs_formalism = 'nagaitsev' # can be 'nagaitsev' or 'kinetic'
        # bunch parameters
        if not hasattr(self, 'bunch'):
            self.bunch = 'unmatched' # can be 'matched' or 'unmatched'
        # phase space snapshots: save first n_phasespace_turns turns, subsampled to n_phasespace_sample particles
        if not hasattr(self, 'n_phasespace_turns'):
            self.n_phasespace_turns = 200
        if not hasattr(self, 'n_phasespace_sample'):
            self.n_phasespace_sample = 5000
        if not hasattr(self, 'damping_time'):
            self.damping_time = DAMPER_GAIN
        if not hasattr(self, 'is_resumed'):
            self.is_resumed = False
        # per-particle tune (NAFF) computation — expensive; CLI/env: --compute_tunes
        if not hasattr(self, 'compute_tunes'):
            self.compute_tunes = True
        # v61: moments computation (TMCI analysis)
        if not hasattr(self, 'compute_moments'):
            self.compute_moments = True
        if not hasattr(self, 'max_mom_order'):
            self.max_mom_order = 10
        # v61: physical bunch intensity override (replaces beam_param default Np)
        if not hasattr(self, 'Np_override'):
            self.Np_override = None
        # v22: RF frequency [Hz] and bunch length [m] overrides (None = parameter table)
        if not hasattr(self, 'rf_freq_override'):
            self.rf_freq_override = None
        if not hasattr(self, 'sigmaz_override'):
            self.sigmaz_override = None
        if not hasattr(self, 'emit_scale'):
            self.emit_scale = None
        # Taper on/off (None = TAPER key of the parameter table)
        if not hasattr(self, 'taper_override'):
            self.taper_override = None
        # Map cut points, colon-separated element names (None = one map at the kick point)
        if not hasattr(self, 'map_cuts'):
            self.map_cuts = None
        # Longitudinal jitter (v60): coherent zeta offset at injection
        if not hasattr(self, 'jitter_l'):
            self.jitter_l = False
        if not hasattr(self, 'jitter_l_amplitude'):
            self.jitter_l_amplitude = 0.0
        # v62: transverse jitter — coherent x/y offset at injection
        if not hasattr(self, 'jitter_t'):
            self.jitter_t = False
        if not hasattr(self, 'jitter_t_amplitude'):
            self.jitter_t_amplitude = 0.0
        # Energy error at injection: coherent delta offset
        if not hasattr(self, 'jitter_d'):
            self.jitter_d = False
        if not hasattr(self, 'jitter_d_amplitude'):
            self.jitter_d_amplitude = 0.0
        if not hasattr(self, 'ramp'):
            self.ramp = False
        if self.ramp and self.ramp_file is None:
            # No default cycle: the old one was the PA31 file (KNOWN_ISSUES 3)
            raise ValueError("❌ Ramp run without a cycle file: pass --ramp_file")
        # v62: frozen space charge
        if not hasattr(self, 'num_spacecharge_interactions'):
            self.num_spacecharge_interactions = 360

    #@timeit
    def _set_params(self, **kw):
        """
        Sets up parameters and writes inputs to the HDF5 file.
        Modified for MPI: Only Rank 0 writes to HDF5.
        """
        self.param = beam_param(self.mode, self.param_file, self.energy_point)
        self._check_input_versions()
        for key, value in self.param.__dict__.items():
            setattr(self, key, value)
            self._inputs[key] = value

        # Taper of the table unless --taper is given
        if self.taper_override is not None:
            self.taper = self._inputs['taper'] = self.taper_override

        # v61: override physical bunch intensity for TMCI scans
        if self.Np_override is not None:
            self.Np = self.Np_override
            self._inputs['Np'] = self.Np
            if self.rank == 0:
                print(f'   Np overridden to {self.Np:.3e} (TMCI intensity scan)')

        # v22: RF frequency override at fixed RF voltage (fixed RF budget).
        # Qs ∝ sqrt(h) at fixed V, so the table Qs is rescaled; it is saved to moments/Q_s
        # and normalises the TMCI mode axis.
        if self.rf_freq_override is not None:
            f_table = self.freq
            self.freq = float(self.rf_freq_override)
            self.Qs = self.Qs * np.sqrt(self.freq / f_table)
            self.lambdaRF = cons.c / self.freq
            self.h = self.freq / self.frev
            for key in ('freq', 'Qs', 'lambdaRF', 'h'):
                self._inputs[key] = getattr(self, key)
            if self.rank == 0:
                print(f'   RF frequency overridden: {f_table/1e6:.2f} → {self.freq/1e6:.2f} MHz '
                      f'(V = {self.Vtot/1e6:.2f} MV fixed, Qs = {self.Qs:.5f})')
        if self.sigmaz_override is not None:
            self.sigmaz = float(self.sigmaz_override)
            self._inputs['sigmaz'] = self.sigmaz
            if self.rank == 0:
                print(f'   Bunch length overridden: sigma_z = {self.sigmaz*1e3:.3f} mm')
        if self.emit_scale is not None:
            self.epsnx *= self.emit_scale
            self.epsny *= self.emit_scale
            self._inputs['epsnx'], self._inputs['epsny'] = self.epsnx, self.epsny
            if self.rank == 0:
                print(f'   Emittances scaled by {self.emit_scale:g}: epsnx = {self.epsnx:.3e} m, '
                      f'epsny = {self.epsny:.3e} m')

        self.limit_z = 3 * self.sigmaz

        # Slice width as the input (KNOWN_ISSUES 42): the count covers
        # the window and the window grows to count * dz, so dz is exact.
        # The guard keeps a width that divides the window from adding a
        # slice by rounding.
        if self.wake or self.transverse_damper:
            if self.wake_dz is None:
                if not self.wake:
                    raise SystemExit('--wake_dz (WAKE_DZ) is required with the damper and no wake')
                # default: the table smoothing over M_SLICES
                self.wake_dz = default_dz(self.wakefile)
                self._inputs['wake_dz'] = self.wake_dz
            span = 2 * self.wake_window * self.sigmaz
            self.n_slices_wake = int(np.ceil(span / self.wake_dz - 1e-9))
            self._inputs['n_slices_wake'] = self.n_slices_wake
        
        # --- Context Selection ---
        if self.kernel == 'gpu':
            import cupy
            cupy.cuda.Device().use()
            self.context2 = xo.ContextCupy()
            if self.rank == 0: print('Running in GPU mode')
        elif self.kernel == 'omp':
            self.context2 = xo.ContextCpu(omp_num_threads="auto")
            if self.rank == 0: print('Running in OMP mode')
        else:
            self.context2 = xo.ContextCpu()
            if self.rank == 0: print('Running in CPU mode')
        
        self.context = xo.ContextCpu()
        self.lag_rf = 180

        # --- HDF5 Writing (Rank 0, fresh runs: _set_path opened the file) ---
        if self.output_data is not None:
            # Save Inputs
            if hasattr(self, '_inputs') and self._inputs:
                for key, value in self._inputs.items():
                    if key == 'code':
                        continue
                    try:
                        # Conversion logic for strings/lists
                        if isinstance(value, str):
                            data_to_save = np.bytes_(value)
                        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
                            data_to_save = np.array(value, dtype='S')
                        else:
                            data_to_save = value
                        
                        self._inputs_group.create_dataset(key, data=data_to_save)
                    except Exception as e:
                        print(f"[HDF5 WARNING] Skipping key '{key}': {e}")

            # Save Metadata
            metadata = {
                'author': 'Adnan Ghribi',
                'date': date.today().strftime("%Y-%m-%d"),
                'project': 'FCC-ee High Energy Booster',
                'simulation_software': 'XSuite',
                **self._inputs.get('code', {}),
                **{f'input_{role}_{k}': v for role, rec in input_record(self.input_files()).items()
                   for k, v in rec.items()},
            }
            for key, value in metadata.items():
                self._metadata.create_dataset(key, data=value)

            # v61: save tune parameters needed for TMCI FFT analysis into moments group
            if self._moments_group is not None:
                self._moments_group.create_dataset('Q_s', data=self.Qs)
                self._moments_group.create_dataset('Q_x', data=self.Qx)
                self._moments_group.create_dataset('Q_y', data=self.Qy)
            self.output_data.close()
            self.output_data = None

    #@timeit
    def _set_path(self):
        """
        Sets up the directory structure and initializes the HDF5 file.
        Modified for MPI: Only Rank 0 manages the filesystem and file handles.
        """
        parent_dir = os.getcwd()
        self.input_dir = os.path.join(parent_dir, '_inputs')
        
        # Directory naming logic
        if self.dir_name is not None:
            self.dir_ = self.dir_name + '/'
        else:
            self.dir_ = f'part{int(self.Np / 1e10)}e10_freq{int(self.freq * 1e-6)}_sz{self.sigmaz}_mode_{self.mode}/'
        
        # Results root of the current site (sites/<site>.env)
        self.res_directory = os.path.join(site_roots()[1], self.dir_)

        self.fig_directory = os.path.join(self.res_directory, 'figures/')
        self.data_directory = os.path.join(self.res_directory, 'data/')

        # --- STEP 1: Filesystem Creation (Rank 0 ONLY) ---
        if self.rank == 0:
            os.makedirs(self.res_directory, exist_ok=True)
            os.makedirs(self.fig_directory, exist_ok=True)
            os.makedirs(self.data_directory, exist_ok=True)

        # --- STEP 2: MPI Synchronization ---
        # Ensure directories exist before any rank tries to define file paths
        comm.Barrier()

        # --- STEP 3: Output file ---
        # Every turn tracked so far, appended by _append_turns at each
        # checkpoint. Closed between writes: a killed job leaves it readable.
        self.output_statistics_file = os.path.join(self.data_directory, "output_combined.h5")

        # --- STEP 4: New file on a fresh run (Rank 0 ONLY) ---
        # Open for the inputs and metadata written in _set_params, which
        # closes it. A resumed run already holds them.
        self.output_data = None
        self._metadata = self._inputs_group = self._moments_group = None
        if self.rank == 0 and not getattr(self, 'is_resumed', False):
            self.output_data = h5py.File(self.output_statistics_file, "w")
            self.output_data.attrs["turns_written"] = 0
            self._metadata = self.output_data.create_group("metadata")
            self._inputs_group = self.output_data.create_group("inputs")
            self._moments_group = self.output_data.create_group("moments")
            print(f"Rank 0: created {os.path.basename(self.output_statistics_file)}")

        # Final Barrier to ensure Rank 0 has finished file initialization
        comm.Barrier()
    
    @contextmanager
    def silence_worker(self):
        """Forcibly redirects stdout and stderr to devnull for workers."""
        if self.rank != 0:
            with open(os.devnull, 'w') as fnull:
                with redirect_stdout(fnull), redirect_stderr(fnull):
                    yield
        else:
            yield
                
    #@timeit
    def _set_line_param(self):
        """Modified MPI version: Rank 0 computes physics; all ranks build trackers."""
        # --- SILENCE WORKERS ---
        if self.rank != 0:
            import logging
            # Silence standard python logging
            logging.getLogger('xobjects').setLevel(logging.ERROR)
            logging.getLogger('xtrack').setLevel(logging.ERROR)
            # Some versions use a specific progress bar setting
            import xobjects as xo
            xo.context.progress_bar = False
        
        # --- Step 1: Load and Slice on Rank 0 ---
        line_dict = None
        if self.rank == 0:
            try:
                print(f'Rank 0: Loading and slicing lattice from {self.optics_file}...')
                line = xt.Line.from_json(self.optics_file)
                # The table check runs at this energy (_check_table_vs_twiss)
                self.file_energy = line.particle_ref.energy0[0]
                # Run energy before the taper: the file's own reference
                # energy would set delta_taper and the cavity lag_taper
                line.particle_ref = xp.Particles(
                    mass0=self.mass, q0=self.q0, gamma0=self.gamma)

                # v22: drive the lattice RF knobs from the run parameters so that lattice and
                # map origins share one RF system. The v26.1 lattice ships 50.1 MV at
                # harmonic_number * f_rev = 801.57 MHz (f_rev stale vs C), lag 180° (no U0
                # compensation), whereas the map uses the table (800 MHz, 64.25 MV).
                f_rev = line.particle_ref.beta0[0] * cons.c / self.C
                line.vars['f_rev'] = f_rev
                line.vars['harmonic_number'] = self.freq / f_rev
                line.vars['rf_voltage'] = self.Vtot / 1e6               # knob in MV
                line.vars['rf_lag'] = 0.5 - np.arcsin(min(self.U0 / self.Vtot, 1.0)) / (2 * np.pi)
                cav = line.get_elements_of_type(xt.Cavity)[1][0]
                print(f'   Lattice RF set from run parameters: f = {line[cav].frequency/1e6:.3f} MHz, '
                      f'V = {line[cav].voltage/1e6:.2f} MV, lag = {line[cav].lag:.3f}°')

                line.slice_thick_elements(slicing_strategies=SLICING)
                line.build_tracker()
                self._match_tunes(line)
                if not self._inputs.get('chromaticity', 1):
                    self._match_chromaticity(line)
                if self.taper:
                    line.replace_all_repeated_elements()
                    line.configure_radiation(model='mean')
                    line.compensate_radiation_energy_loss()
                    line.configure_radiation(model=None)
                    print('   Lattice tapered to the local energy '
                          '(TAPER in the table or --taper)')
                self._check_table_vs_twiss(line)

                line_dict = line.to_dict()
            except Exception as e:
                raise RuntimeError(f"❌ Failed to load/slice lattice on Rank 0: {e}")
            
        # --- Step 2: Broadcast Lattice to all ranks ---
        # line_dict = comm.bcast(line_dict, root=0)
        # self.line = xt.Line.from_dict(line_dict)
        # self.env = self.line.env
        
        # --- Step 2: Broadcast Lattice to all ranks ---
        line_dict = comm.bcast(line_dict, root=0)

        # To silence the internal Xsuite prints/progress bars on workers:
        if self.rank != 0:
            import os, sys
            # Temporarily hide worker output during the heavy dictionary loading
            _stdout = sys.stdout
            sys.stdout = open(os.devnull, 'w')

        try:
            # Wrap the noisy dictionary loading in the silencer
            with self.silence_worker():
                self.line = xt.Line.from_dict(line_dict)
                self.env = self.line.env
            if self.rank == 0:
                print(f"✓ Line successfully loaded on all {self.size} ranks.")   
        finally:
            if self.rank != 0:
                sys.stdout.close()
                sys.stdout = _stdout # Restore stdout for workers

        if self.rank == 0:
            print(f"✓ Done loading line from dict on all {self.size} ranks.")
        
        # --- Step 3: Reference Particle and Tracker (All Ranks) ---
        context = self.context2 if self.kernel != 'cpu' else self.context
        self.line.particle_ref = xp.Particles(mass0=self.mass, q0=self.q0, gamma0=self.gamma)
        self.line.build_tracker(_context=context)
        
        if self.rank == 0:
            print(f'✓ Tracker built successfully on {self.kernel.upper()}')

        # --- Step 4: Physics Analysis (Rank 0 ONLY) ---
        physics_params = {}
        if self.rank == 0:
            try:
                import xobjects as xo
                # FORCE a single-threaded CPU context for Twiss
                optics_context = xo.ContextCpu() # This avoids the OpenMP Twiss error
                
                # Temporary "clean" line for optics
                # We use the dict to ensure no multi-threaded context is attached yet
                line_for_twiss = xt.Line.from_dict(self.line.to_dict())
                line_for_twiss.particle_ref = self.line.particle_ref.copy()
                line_for_twiss.build_tracker(_context=optics_context)
                # Amplitude Detuning
                if self.detuning:
                    det_ = line_for_twiss.get_amplitude_detuning_coefficients(
                        nemitt_x=self.epsnx, nemitt_y=self.epsny, num_turns=500
                    )
                    physics_params.update({'det_xx': det_['det_xx'], 'det_yy': det_['det_yy'],
                                           'det_xy': det_['det_xy'], 'det_yx': det_['det_yx']})
                    if not self.detuning_cross:
                        physics_params.update(det_xy=0.0, det_yx=0.0)
                    print("Amplitude detuning [1/m]: " + ", ".join(
                        f"{k} {physics_params[k]:.4g}" for k in ('det_xx', 'det_xy', 'det_yx', 'det_yy')))
                
                # Radiation and Twiss
                line_for_twiss.configure_radiation(model='mean')
                tw = line_for_twiss.twiss(method="6d", eneloss_and_damping=True)
                
                # Extract basic twiss results
                physics_params.update({
                    'C': tw.s[-1], 'qx': tw.qx, 'qy': tw.qy, 'dqx': tw.dqx, 'dqy': tw.dqy,
                    'ddqx': tw.ddqx, 'ddqy': tw.ddqy,
                    'eneloss_turn': tw.eneloss_turn, 'bets0': tw.bets0
                })

                # Kick point (map optics, IBS kick, coupling noise): among the points with
                # Hx below HX_FREE of the ring average, the one closest to the smooth beta
                # in both planes (V23_PLAN.md step 3, KNOWN_ISSUES 16).
                hx = tw.gamx * tw.dx**2 + 2 * tw.alfx * tw.dx * tw.dpx + tw.betx * tw.dpx**2
                hx_mean = np.sum(hx[:-1] * np.diff(tw.s)) / tw.s[-1]
                free = np.flatnonzero(hx < HX_FREE * hx_mean)
                smooth = tw.s[-1] / (2 * np.pi * np.array([tw.qx, tw.qy]))
                dev = np.maximum(np.abs(np.log(tw.betx[free] / smooth[0])),
                                 np.abs(np.log(tw.bety[free] / smooth[1])))
                idx = int(free[np.argmin(dev)])
                print(f'   Kick point {tw.name[idx]}: s {tw.s[idx]:.2f} m, beta {tw.betx[idx]:.2f} / '
                      f'{tw.bety[idx]:.2f} m, Hx {hx[idx]:.2e} m (ring average {hx_mean:.2e} m)')
                d = 1 if self.dispersion else 0
                physics_params.update({
                    'index': idx, 'betax': tw.betx[idx], 'betay': tw.bety[idx],
                    'alphax': tw.alfx[idx], 'alphay': tw.alfy[idx],
                    'dx': d * tw.dx[idx], 'dpx': d * tw.dpx[idx],
                    'dy': d * tw.dy[idx], 'dpy': d * tw.dpy[idx],
                    'damping_constants': tw.damping_constants_turns,
                    'beta_end': (tw.betx[-1], tw.bety[-1]),
                    'eq_gemitt': [tw.eq_gemitt_x, tw.eq_gemitt_y, tw.eq_gemitt_zeta],
                    'alpha_p': tw.momentum_compaction_factor,
                    'co_rad': tw.particle_on_co.to_dict(),
                    'W_rad': tw.W_matrix[0],
                })
                # The taper's RF phase (compensate_radiation_energy_loss
                # sets it per cavity), voltage weighted for the one map
                # RF segment
                cav = [line_for_twiss[n] for n in
                       line_for_twiss.get_elements_of_type(xt.Cavity)[1]]
                physics_params['lag_taper'] = float(np.average(
                    [c.lag_taper for c in cav],
                    weights=[abs(c.voltage) for c in cav]))
                # Wake kick points (KNOWN_ISSUES 46): n over the ring
                # and, with a local table, the exit of the cavities
                end = len(line_for_twiss.element_names)
                points = []
                if self.wake:
                    points = list(zip(
                        *wake_kick_points(tw.s, self.wake_kicks), [False] * self.wake_kicks))
                    if self.wake_local:
                        points.append((1 + max(
                            i for i, e in enumerate(line_for_twiss.elements)
                            if isinstance(e, xt.Cavity)), 1.0, True))
                points = [{'index': i, 'name': tw.name[i], 's': tw.s[i], 'weight': w,
                           'local': local, 'beta': (tw.betx[i], tw.bety[i]), 'dx': tw.dx[i]}
                          for i, w, local in points]
                physics_params['wake_points'] = points
                if self.origin == 'map':
                    cuts = map_cut_indices(line_for_twiss, idx, self.map_cuts,
                                           [p['index'] for p in points])
                    ebe = line_for_twiss.compute_one_turn_matrix_finite_differences(
                        particle_on_co=tw.particle_on_co.copy(),
                        steps_r_matrix=tw.steps_r_matrix,
                        element_by_element=True)['R_matrix_ebe']
                    diffusion = segment_diffusion(ebe, tw, cuts + [end])
                    # Chromatic phase without radiation, as the 4d twiss needs
                    line_for_twiss.configure_radiation(model=None)
                    chroma = segment_chromaticity(
                        line_for_twiss, cuts, tw.delta[cuts[1:] + [end]])
                    physics_params['map_segments'] = map_segments(
                        line_for_twiss, tw, *chroma[:4], diffusion,
                        self.dispersion)
                    # Lattice optics in delta where the collective
                    # elements kick (KNOWN_ISSUES 36): the map line end
                    # and the wake kick points
                    def frame(i):
                        return {
                            'fit': chroma[4][chroma[0].index(i)],
                            'delta_co': tw.delta[i],
                            'beta0': [tw.betx[i], tw.bety[i]],
                            'alpha0': [tw.alfx[i], tw.alfy[i]],
                            'disp': [d * tw[f][i]
                                     for f in ('dx', 'dpx', 'dy', 'dpy')]}
                    physics_params['chromatic_frame'] = frame(end)
                    for p in points:
                        p['frame'] = frame(p['index'])
                    if not self.ramp and self.dispersion:
                        # Lattice segment matrices for SegmentLinear
                        # (_set_map), with mean radiation
                        for s, m in zip(physics_params['map_segments'],
                                        segment_matrices(ebe, cuts + [end])):
                            s['m_lat'] = m
                    physics_params['map_kick_segment'] = cuts.index(idx)
                    physics_params['map_cut_indices'] = chroma[0]
                    # Kept for the orbit along the cycle (_lattice_orbit)
                    self.orbit_line = line_for_twiss

            except Exception as e:
                raise RuntimeError(f"❌ Physics analysis failed on Rank 0: {e}")

        # --- Step 5: Broadcast Physics Parameters to All Workers ---
        physics_params = comm.bcast(physics_params, root=0)

        # Assign values back to self for all ranks
        self.det_xx = physics_params.get('det_xx', 0)
        self.det_yy = physics_params.get('det_yy', 0)
        self.det_xy = physics_params.get('det_xy', 0)
        self.det_yx = physics_params.get('det_yx', 0)
        self.C, self.qx, self.qy = physics_params['C'], physics_params['qx'], physics_params['qy']
        self.dqx, self.dqy = physics_params['dqx'], physics_params['dqy']
        self.ddqx, self.ddqy = physics_params['ddqx'], physics_params['ddqy']
        self.map_segments = physics_params.get('map_segments')
        self.chromatic_frame = physics_params.get('chromatic_frame')
        self.wake_points = physics_params.get('wake_points', [])
        self.map_kick_segment = physics_params.get('map_kick_segment')
        self.map_cut_indices = physics_params.get('map_cut_indices')
        self.alpha = physics_params['alpha_p']
        self.co_rad = physics_params['co_rad']
        self.W_rad = physics_params['W_rad']
        self.lag_taper = physics_params['lag_taper']
        if self.rank == 0:
            print(f"   Map chromaticity: dqx {self.dqx:.4f}, dqy {self.dqy:.4f}, "
                  f"ddqx {self.ddqx:.2f}, ddqy {self.ddqy:.2f}")
        self.eneloss_turn = physics_params['eneloss_turn']
        self.index = physics_params['index']
        self.betax, self.betay = physics_params['betax'], physics_params['betay']
        self.beta_end = physics_params['beta_end']
        self.alphax, self.alphay = physics_params['alphax'], physics_params['alphay']
        self.dx, self.dy = physics_params['dx'], physics_params['dy']
        self.dpx, self.dpy = physics_params['dpx'], physics_params['dpy']
        self.beta_s = physics_params['bets0']

        # Quantum Noise Configuration (All Ranks use shared params)
        dc = physics_params['damping_constants']
        eq = physics_params['eq_gemitt']
        self.damping_rate_emit_h, self.damping_rate_emit_v = 2*dc[0], 2*dc[1]
        self.damping_rate_emit_zeta = 2*dc[2]

        if self.gaussian_noise:
            # Vertical: the table coupling times eq_gemitt_x, a source
            # the lattice does not have (the map takes the lattice's own
            # from its diffusion, segment_diffusion).
            self.coupling_noise_ampl_py = np.sqrt(
                2 * self.coupling * eq[0] * self.damping_rate_emit_v / self.betay)
            self.coupling_emit_y = self.coupling * eq[0]
        else:
            self.coupling_emit_y = 0
            self.coupling_noise_ampl_py = 0

        if self.rank == 0:
            print('='*70)
            print(f'✅ Lattice parameter setup complete (Rank 0 Broadcasted to {self.size} ranks)')
            print(f'   Qx={self.qx:.4f}, Qy={self.qy:.4f}, C={self.C:.2f}m')
            print('='*70)

    #@timeit
    def _set_ramp(self):
        """
        Set up energy ramp with MPI synchronization.
        Ensures all ranks use the same energy and voltage program.
        """
        ramp_path = self.ramp_file
        ramp_data = None

        # Step 1 & 2: Load data on Rank 0 and Broadcast (or all read)
        # For small pickle files, all ranks reading is fine, but we'll use Rank 0 guards for prints.
        if not os.path.exists(ramp_path):
            raise RuntimeError(f"❌ Ramp file not found: {ramp_path}")

        try:
            if self.rank == 0:
                print(f'Loading energy ramp from {os.path.basename(ramp_path)}')
            
            with open(ramp_path, 'rb') as f:
                ramp_data = pickle.load(f)
            
            # Step 3: Extract and Validate (Data must be identical across ranks)
            t_s = list(ramp_data['turn']['time_ramp_s'])
            energy_ramp_eV = list(ramp_data['turn']['energy_ramp_eV'])
            V_ramp = list(ramp_data['turn']['voltage_ramp_V'])

            if self.rank == 0:
                print(f'✓ Ramp data loaded and validated ({len(t_s)} points)')
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to load/validate ramp: {e}")

        # Step 4: Create energy program on ALL ranks
        # The EnergyProgram handles the reference energy shift turn-by-turn
        try:
            # The cycle files hold the total energy, as the parameter
            # table (KNOWN_ISSUES 21); xtrack takes the kinetic one.
            self.energy_program = xt.EnergyProgram(
                t_s=t_s,
                kinetic_energy0=np.array(energy_ramp_eV) - self.mass
            )
        except Exception as e:
            raise RuntimeError(f"❌ Failed to create energy program: {e}")

        # Step 5: Apply ramp to lattice or map (ALL ranks must do this)
        try:
            active_line = self.line if self.origin == 'lattice' else self.line_map
            active_line.energy_program = self.energy_program
            
            # Setup the voltage function (PieceWiseLinear)
            active_line.functions['fun_v_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=V_ramp)
            
            # Link voltage to time
            # Using self.line.ref['t_turn_s'] ensures the voltage updates as turns progress
            voltage_expr = active_line.functions['fun_v_rf'](active_line.ref['t_turn_s'])

            # The values of _set_line_param are those of the injection energy.
            # Twiss with radiation of the V26.1 lattice, 20 to 45.6 GeV, gives to 1e-3:
            # energy loss E^4. Damping per turn E^3 and diffusion E^5, each times the
            # lattice along the cycle (_lattice_orbit), which moves (toy ring: Jx
            # -0.33 %, horizontal diffusion -0.2 % from injection to top).
            ref = self.line.particle_ref
            energy = np.array(energy_ramp_eV)
            self.ramp_t_s = t_s
            self.ramp_scale = scale = energy / float(ref.energy0[0])
            follow = partial(self._follow, active_line)
            eneloss_arr = self.eneloss_turn * scale**4
            # xtrack convention: energy_gain = V * sin(lag_rf * pi/180). The RF supplies
            # the energy loss and the energy gain of the turn (KNOWN_ISSUES 13).
            ratio = np.clip((eneloss_arr + np.gradient(energy)) / np.array(V_ramp), -1.0, 1.0)
            lag_rf_arr = 180.0 - np.rad2deg(np.arcsin(ratio))

            if self.origin == 'lattice':
                cavities = active_line.get_elements_of_type(xt.Cavity)[1]
                lag_expr = follow('fun_lag_rf', lag_rf_arr)
                for cavity in cavities:
                    active_line[cavity].voltage = voltage_expr / len(cavities)
                    active_line[cavity].lag = lag_expr
                active_line['t_turn_s'] = 0

                if self.rank == 0:
                    print(f'✓ RF voltage and lag follow the cycle on {len(cavities)} cavities '
                          f'(V0={V_ramp[0]/1e6:.2f} MV, lag0={lag_rf_arr[0]:.4f}°)')

            elif self.origin == 'map':
                lag_expr = follow('fun_lag_rf', lag_rf_arr)
                p0c = float(ref.p0c[0])
                orbit = comm.bcast(
                    self._lattice_orbit(energy, V_ramp, eneloss_arr)
                    if self.rank == 0 else None, root=0)
                for k, (name, seg) in enumerate(zip(self.map_names, self.map_segments)):
                    m = self.env.elements[name]
                    loss_el = self.env.elements[self.map_loss[k]]
                    share = seg['share']
                    if seg['rf']:
                        m.voltage_rf[0] = voltage_expr
                        # The lattice cavities keep their lag_taper
                        m.lag_rf[0] = lag_expr + self.lag_taper
                    # pzeta damps on the loss element (the main one for RF)
                    # x, px (y, py) at half the emittance rate each, as
                    # _set_map; pzeta last: its d sets the centre below
                    for i, p, rate, el in (
                            (0, 0, self.damping_rate_emit_h / 2, m),
                            (1, 0, self.damping_rate_emit_h / 2, m),
                            (2, 1, self.damping_rate_emit_v / 2, m),
                            (3, 1, self.damping_rate_emit_v / 2, m),
                            (5, 2, self.damping_rate_emit_zeta, loss_el)):
                        d = np.exp(-rate * share * scale**3
                                   * orbit['partition'][:, p])
                        el.damping_factors[i, i] = follow(f'fun_damping_{i}_{k}', d)
                    # Orbit terms: the injection map plus the lattice
                    # closed-orbit change along the cycle
                    ptau_co = seg['ptau_co'] + orbit['ptau_co'][:, k]
                    centre = (1 / d - 1) * ptau_co * p0c * scale
                    loss_el.energy_increment = follow(
                        f'fun_energy_increment_{k}', -eneloss_arr * share + centre)
                    self.env.elements[f'{name}_zeta'].dzeta = follow(
                        f'fun_zeta_shift_{k}',
                        -(seg['zeta_shift'] + orbit['zeta_shift'][:, k]))
                    # Quadrupole radiation: K as the energy loss, E^4;
                    # transverse closed orbit, the map's own (lring),
                    # E^3: the lattice orbit has a transverse part the
                    # map does not follow (V23_PLAN.md step 7, fix 3).
                    # delta_co follows the map orbit as ptau_co above,
                    # taken at the segment entrance (exit of k - 1): off
                    # it, cd (delta - delta_co)^2 is linear in delta and
                    # damps z (KNOWN_ISSUES 33)
                    q = self.env.elements[f'{name}_quad_rad']
                    for f in ('cx', 'cy', 'cd'):
                        setattr(q, f, follow(f'fun_quad_rad_{f}_{k}', getattr(q, f) * scale**4))
                    for f in ('x_co', 'px_co', 'y_co', 'py_co'):
                        setattr(q, f, follow(f'fun_quad_rad_{f}_{k}', getattr(q, f) * scale**3))
                    q.delta_co = follow(f'fun_quad_rad_delta_co_{k}',
                                        q.delta_co + orbit['ptau_co'][:, k - 1])
                    # Quantum excitation: the lattice diffusion along the
                    # cycle (_lattice_orbit), E^5 between the nodes. Root
                    # sqrtm(C) u, continuous along the cycle; u the
                    # directions of the orthogonal columns of xtrack's
                    # root u sqrt(s) at injection: equal to it there,
                    # times E^2.5 where C scales E^5
                    if m.correlated_gauss_noise:
                        cov = self._segment_noise(
                            seg, seg['diffusion'] + orbit['diffusion'][:, k])
                        root0 = np.array(m.gauss_noise_matrix)
                        norm = np.linalg.norm(root0, axis=0)
                        u_inj = np.divide(root0, norm, where=norm > 0,
                                          out=np.zeros_like(root0))
                        root = sqrt_psd(cov) @ u_inj * scale[:, None, None]**2.5
                        for i, j in zip(*np.nonzero(np.abs(root).max(0))):
                            m.gauss_noise_matrix[i, j] = follow(
                                f'fun_noise_{i}{j}_{k}', root[:, i, j])
                active_line['t_turn_s'] = 0

                if self.rank == 0:
                    print(f'✓ RF, energy loss, damping and quantum noise follow the cycle on the map '
                          f'(V0={V_ramp[0]/1e6:.2f} MV, lag0={lag_rf_arr[0]:.4f}°)')

        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Error applying ramp to line: {e}")

        if self.rank == 0:
            print('='*70)
            print('✅ Energy ramp setup complete')
            print('='*70)

    def _lattice_orbit(self, energy, v_ramp, eneloss):
        """Change of the segment_orbit terms of the lattice from the
        injection energy, per turn of the ramp file: [turn, segment];
        'partition': damping constants over their injection values
        scaled E^3, [turn, plane x y zeta]; 'diffusion': change of the
        segment_diffusion over E^5, [turn, segment, 6, 6].

        6d twiss with mean radiation of the tracked lattice (tapered at
        injection) at ORBIT_NODES energies, each with the cycle voltage
        of the first turn there and the lag that supplies the energy
        loss alone, and at the start of every plateau of the cycle with
        its voltage (an overshoot cycle's flat top lies below the
        maximum); linear in energy in between."""
        if energy[0] != energy.min():
            raise ValueError(
                "Ramp file: the cycle must start at its lowest energy")
        line = self.orbit_line
        line.configure_radiation(model='mean')
        cavities = line.get_elements_of_type(xt.Cavity)[1]
        ref = self.line.particle_ref
        cuts = self.map_cut_indices
        turns = {energy[i]: i for i in (
            int(np.argmax(energy >= e))
            for e in np.linspace(energy[0], energy.max(), ORBIT_NODES))}
        held = np.flatnonzero(np.diff(energy) == 0)
        turns.update({energy[i]: int(i)
                      for i in held[np.diff(held, prepend=-2) > 1]})
        nodes = np.array(sorted(turns))
        terms, damping, diffusion = [], [], []
        for e in nodes:
            i = turns[e]
            line.particle_ref = xt.Particles(
                mass0=ref.mass0, q0=ref.q0, energy0=e)
            lag = 180 - np.rad2deg(np.arcsin(eneloss[i] / v_ramp[i]))
            for c in cavities:
                line[c].voltage = v_ramp[i] / len(cavities)
                line[c].lag = lag
            tw = line.twiss(method='6d', eneloss_and_damping=True)
            damping.append(tw.damping_constants_turns / e**3)
            ebe = line.compute_one_turn_matrix_finite_differences(
                particle_on_co=tw.particle_on_co.copy(),
                steps_r_matrix=tw.steps_r_matrix,
                element_by_element=True)['R_matrix_ebe']
            # The map keeps the injection optics along the cycle: the
            # node diffusion goes over in betatron normal form, which
            # keeps the action diffusion of the lattice
            disp, twiss = ('dx', 'dpx', 'dy', 'dpy'), ('betx', 'alfx', 'bety', 'alfy')
            d = []
            for seg, b, q in zip(self.map_segments, cuts[1:],
                                 segment_diffusion(ebe, tw, cuts)):
                on = 0.0 if seg['rf'] or not self.dispersion else 1.0
                lattice = (betatron_frame(*(tw[f][b] for f in twiss)),
                           to_betatron(*(on * tw[f][b] for f in disp)))
                to_map = np.linalg.solve(
                    to_betatron(*(on * seg[f][1] for f in disp)),
                    betatron_frame(*(seg[f][1] for f in twiss))
                    @ np.linalg.solve(*lattice))
                d.append(to_map @ q @ to_map.T)
            d = np.array(d) / (e / nodes[0])**5
            if not self.dispersion:
                # Uncoupled as map_segments
                d[:, :4, 4:] = d[:, 4:, :4] = 0
            diffusion.append(d)
            gamma0 = tw.particle_on_co.gamma0[0]
            eta = tw.momentum_compaction_factor - 1 / gamma0**2
            terms.append([
                segment_orbit(tw, a, b, eta, seg['slippage_length'])
                for a, b, seg in zip(cuts[:-1], cuts[1:], self.map_segments)])
            ratio = [*(damping[-1] / damping[0]),
                     *(d[:, n, n].sum() / diffusion[0][:, n, n].sum()
                       for n in (1, 5))]
            print(f'   Lattice orbit at {e / 1e9:.3f} GeV (turn {i}): zeta_co '
                  f'{tw.zeta[0] * 1e6:+.2f} um, delta_co {tw.delta[0]:+.3e}, '
                  'partition x y zeta, diffusion over E^5 px pzeta / injection '
                  + ' '.join(f'{r:.5f}' for r in ratio))
        damping = np.array(damping) / damping[0]
        out = {'partition': np.array(
            [np.interp(energy, nodes, p) for p in damping.T]).T}
        node = {key: np.array([[seg[key] for seg in t] for t in terms])
                for key in ('ptau_co', 'zeta_shift')}
        node['diffusion'] = np.array(diffusion)
        for key, values in node.items():
            out[key] = np.apply_along_axis(
                lambda y: np.interp(energy, nodes, y - y[0]), 0, values)
        return out

    def _match_tunes(self, line):
        """Match the tunes of the sliced line to the table: slicing lowers them."""
        missing = [k for k in TUNE_KNOBS if k not in line.vars]
        if missing:
            raise RuntimeError(f"❌ Tune knobs {missing} not in the lattice")
        q0 = line.twiss4d()
        line.match(method='4d', vary=xt.VaryList(list(TUNE_KNOBS), step=1e-9),
                   targets=xt.TargetSet(qx=self.Qx, qy=self.Qy, tol=1e-6))
        print(f'   Tunes after slicing {q0.qx:.5f} {q0.qy:.5f}, matched to {self.Qx} {self.Qy} '
              f'with {TUNE_KNOBS}')

    def _match_chromaticity(self, line):
        """Q' = 0 on the lattice, tunes held: one factor per arc sextupole pair.

        Q'' stays what the matched sextupoles give; the map takes Q' and Q''
        from this line."""
        for knob, pair in CHROMA_PAIRS.items():
            line.vars[knob] = 1.0
            for k in pair:
                line.vars[k] = line.vars[k]._value * line.vars[knob]
        q0 = line.twiss4d()
        line.match(method='4d', vary=xt.VaryList([*CHROMA_PAIRS, *TUNE_KNOBS], step=1e-9),
                   targets=[xt.TargetSet(dqx=0, dqy=0, tol=1e-4),
                            xt.TargetSet(qx=self.Qx, qy=self.Qy, tol=1e-6)])
        t = line.twiss4d()
        print(f"   Chromaticity matched: Q' {q0.dqx:.4f} {q0.dqy:.4f} -> {t.dqx:.2e} {t.dqy:.2e}, "
              f"Q'' {t.ddqx:.2f} {t.ddqy:.2f}, factors "
              + ' '.join(f'{k} {line.vars[k]._value:.4f}' for k in CHROMA_PAIRS))

    def _check_table_vs_twiss(self, line):
        """Stop when the sliced, tune-matched lattice and the parameter table disagree.

        Relative difference for C, alpha_p and the equilibrium emittance, absolute for the
        tunes, each within TABLE_TWISS_TOL. The twiss runs at the energy of the
        optics file, where the table holds twiss values: the table scales the
        emittance E^2 to other energies, and at 120 GeV (booster, U0/E 1.4e-2)
        the lattice departs from E^2 by 3e-3 through Jx (V23_PLAN.md step 7,
        rung 3).
        """
        check = line.copy()
        check.particle_ref = xp.Particles(
            mass0=self.mass, q0=self.q0, energy0=self.file_energy)
        # Cavities supply the loss at the file energy: U0 scales E^4
        u0 = self.U0 * (self.file_energy / self.Etot) ** 4
        check.vars['rf_lag'] = (
            0.5 - np.arcsin(min(u0 / self.Vtot, 1.0)) / (2 * np.pi))
        check.build_tracker()
        # The tunes _match_tunes matched: 4d, or with radiation once
        # tapered (the taper scales the magnets to the radiating orbit)
        t4 = None if self.taper else check.twiss4d()
        check.configure_radiation(model='mean')
        if self.taper:
            check.compensate_radiation_energy_loss()
        tw = check.twiss(method='6d', eneloss_and_damping=True)
        t4 = t4 or tw
        # Scaled E^2 to the extraction energy of the table
        scale = (self.E_ext / self.file_energy) ** 2
        diff = {
            'CIRCUMFERENCE': tw.circumference / self.C - 1,
            'QX': t4.qx - self.Qx,
            'QY': t4.qy - self.Qy,
            'ALPHA_P': tw.momentum_compaction_factor / self.alpha - 1,
            'EQ_EMITTANCE_X_EXTRACTION': tw.eq_gemitt_x * scale / self.eq_emit_x_ext - 1,
        }
        print('   Twiss - table: ' + ', '.join(f'{k} {float(d):+.1e}' for k, d in diff.items()))
        bad = {k: float(d) for k, d in diff.items() if abs(d) > TABLE_TWISS_TOL}
        if bad:
            raise RuntimeError(f"❌ Lattice Twiss and parameter table differ by more than "
                               f"{TABLE_TWISS_TOL:g}: {bad}")

    def _follow(self, line, name, values):
        """Expression for a quantity that follows the cycle: values per turn of the ramp file."""
        line.functions[name] = xt.FunctionPieceWiseLinear(x=self.ramp_t_s, y=list(values))
        return line.functions[name](line.ref['t_turn_s'])

    def _segment_noise(self, seg, diffusion):
        """Covariance of the quantum excitation of map segment seg at
        its exit, in the betatron coordinates of the exit
        DispersionShift: the lattice diffusion over the segment
        (segment_diffusion, [..., 6, 6]) plus the vertical source of the
        table coupling on the vertical mode, eq_emit (1 - exp(-rate))
        times the loss share."""
        j = to_betatron(*(0.0 if seg['rf'] else seg[f][1]
                          for f in ('dx', 'dpx', 'dy', 'dpy')))
        w = seg['W_exit'][:, 2:4]
        gy = (self.coupling_emit_y * seg['share']
              * -np.expm1(-self.damping_rate_emit_v))
        return j @ diffusion @ j.T + gy * w @ w.T

    def _segment_linear(self, maps, names):
        """Names with a SegmentLinear after each map segment: the lattice
        segment matrix times the inverse of the map's, about the map
        closed orbit at the segment exit. It places the radiation terms
        where the lattice has them (damping, energy loss linear in the
        betatron coordinates); the map keeps its ring-average share.
        The map optics are checked against the lattice by the validation
        suite (KNOWN_ISSUES 29), not here."""
        full = xt.Line(elements=[m.copy() for m in maps])
        for m in full.elements:
            if isinstance(m, xt.LineSegmentMap):
                m.gauss_noise_matrix = 0
        full._needs_rng = True  # xsuite/xtrack#979
        full.particle_ref = self.line.particle_ref.copy()
        co = full.twiss(method='6d', only_orbit=True)
        ebe = full.compute_one_turn_matrix_finite_differences(
            particle_on_co=co.particle_on_co.copy(),
            element_by_element=True)['R_matrix_ebe']
        idx = [names.index(n) for n in self.map_first] + [len(names)]
        beta0 = self.line.particle_ref.beta0[0]
        out = []
        for k, (seg, m) in enumerate(zip(self.map_segments,
                                         segment_matrices(ebe, idx))):
            b = idx[k + 1]
            c = seg['m_lat'] @ np.linalg.inv(m)
            main = self.env.elements[self.map_names[k]]
            if main.correlated_gauss_noise:
                # The lattice diffusion is given at the segment exit; the
                # map adds it before the exit DispersionShift and this
                # matrix, so its root takes their inverse
                j = to_betatron(*(0.0 if seg['rf'] else seg[f][1]
                                  for f in ('dx', 'dpx', 'dy', 'dpy')))
                main.gauss_noise_matrix = (j @ np.linalg.solve(c, np.linalg.inv(j))
                                           @ np.array(main.gauss_noise_matrix))
            name = f'{self.map_names[k]}_lin'
            self.env.elements[name] = SegmentLinear(matrix=c, co=[
                co.x[b], co.px[b], co.y[b], co.py[b], co.zeta[b],
                co.ptau[b] / beta0])
            out += names[idx[k]:b] + [name]
            if self.rank == 0:
                print(f"   Map segment matrix {k}: |C - I| max "
                      f"{np.abs(c - np.eye(6)).max():.2e}")
        return out

    #@timeit
    def _map_lag(self):
        """RF lag of the map [deg]: from the table U0, as the lattice
        cavities (_set_line), plus their taper phase."""
        return (180 - np.rad2deg(np.arcsin(self.U0 / self.Vtot))
                + self.lag_taper)

    def _set_map(self):
        """
        Modified for MPI: Every rank builds the LineSegmentMap locally.
        Since parameters (qx, betax, etc.) were already broadcasted in _set_line_param,
        all ranks will create identical maps.
        """
        if self.origin == 'map':
            if self.rank == 0:
                print("Constructing LineSegmentMap on all ranks...")

            try:
                # 1. Create the Map segment
                # All variables like self.C, self.qx, etc. are already synced!
                # Lag from the table U0, as the lattice cavities
                # (_set_line), plus their taper phase
                lag = self._map_lag()
                p0c = self.line.particle_ref.p0c[0]
                maps, names, self.map_first, self.map_loss = [], [], [], []
                centres = {}
                longitudinal = dict(longitudinal_mode='nonlinear', frequency_rf=[self.freq],
                                    lag_rf=[lag], momentum_compaction_factor=self.alpha)
                k_rad = radiation_constant(self.line.particle_ref)
                for k, seg in enumerate(self.map_segments):
                    share = seg['share']
                    name = f'ring_map_{k}'
                    # Quadrupole radiation of off-axis particles (HQ),
                    # at the segment entrance with the map optics there;
                    # closed orbit set below from lring
                    maps.append(QuadRadiationLoss(
                        **{f: seg[f][0] for f in ('betx', 'alfx', 'bety', 'alfy',
                                                  'dx', 'dpx', 'dy', 'dpy')},
                        **dict(zip(('cx', 'cy', 'cd'), k_rad * np.array(seg['quad_rad'])))))
                    names.append(f'{name}_quad_rad')
                    self.map_first.append(names[-1])
                    # Per-segment factors exp(-rate share): 1 - rate share
                    # leaves a damping error that grows as the cuts get fewer.
                    # x, px (y, py) damp by the same factor, half the
                    # emittance rate each: the block stays the twiss
                    # transport times a scalar. xtrack damping_rate_x
                    # damps x alone, which bends the optics.
                    damp = {p: -np.expm1(-r * share) for p, r in (
                        ('x', self.damping_rate_emit_h / 2),
                        ('y', self.damping_rate_emit_v / 2),
                        ('pzeta', self.damping_rate_emit_zeta))}
                    # The kernel damps pzeta about zero after the energy
                    # increment; the loss share holds the closed-orbit delta
                    # dependence already. This term moves the damping centre
                    # to the lattice closed orbit at the segment exit.
                    centre = damp['pzeta'] / (1 - damp['pzeta']) * seg['ptau_co'] * p0c
                    loss = -self.eneloss_turn * share + centre
                    slip = seg['slippage_length'] if seg['rf'] else seg['slippage_length'] / 2
                    if not seg['rf']:
                        # Energy loss and its pzeta damping after half the
                        # slip: on the lattice both are spread along the bends.
                        maps.append(xt.LineSegmentMap(
                            length=0, qx=0, qy=0, betx=seg['betx'][0], bety=seg['bety'][0],
                            slippage_length=slip, energy_increment=loss, voltage_rf=[0.0],
                            damping_rate_pzeta=damp['pzeta'], **longitudinal))
                        names.append(f'{name}_loss')
                        centres[names[-1]] = centre
                    self.map_loss.append(names[-1] if not seg['rf'] else name)
                    # Dispersion in DispersionShift pairs around the
                    # segment map, none at the thin RF segment: the cavity
                    # leaves the physical x alone, as on the lattice
                    disp = {f: [0.0, 0.0] if seg['rf'] else seg[f]
                            for f in ('dx', 'dpx', 'dy', 'dpy')}
                    # Quantum excitation at the segment exit. It holds no
                    # RF (the cavities have their own segment), so sigma_delta
                    # stays at equilibrium when the RF changes. xtrack
                    # takes its root.
                    noise = (self._segment_noise(seg, seg['diffusion'])
                             if self.gaussian_noise else None)
                    maps.append(DispersionShift(
                        **{f: d[0] for f, d in disp.items()}, sign=-1))
                    names.append(f'{name}_disp_in')
                    maps.append(xt.LineSegmentMap(
                        length=seg['length'],
                        slippage_length=slip,
                        dnqx=seg['dnqx'],
                        dnqy=seg['dnqy'],
                        **{f: seg[f] for f in ('betx', 'bety', 'alfx', 'alfy')},
                        det_xx=self.det_xx * share,
                        det_xy=self.det_xy * share,
                        det_yx=self.det_yx * share,
                        det_yy=self.det_yy * share,
                        damping_rate_x=damp['x'],
                        damping_rate_px=damp['x'],
                        damping_rate_y=damp['y'],
                        damping_rate_py=damp['y'],
                        damping_rate_pzeta=damp['pzeta'] if seg['rf'] else 0,
                        gauss_noise_matrix=noise,
                        energy_increment=loss if seg['rf'] else 0.0,
                        voltage_rf=[self.Vtot if seg['rf'] else 0.0],
                        **longitudinal,
                    ))
                    names.append(name)
                    if seg['rf']:
                        centres[name] = centre
                    maps.append(DispersionShift(
                        **{f: d[1] for f, d in disp.items()}, sign=1))
                    names.append(f'{name}_disp_out')
                    maps.append(xt.ZetaShift(dzeta=-seg['zeta_shift']))
                    names.append(f'{name}_zeta')
                if self.rank == 0:
                    for seg in self.map_segments:
                        print(f"   Map segment: L {seg['length']:.2f} m, q {seg['dnqx'][0]:.4f} / "
                              f"{seg['dnqy'][0]:.4f}, Q' {seg['dnqx'][1]:.4f} / {seg['dnqy'][1]:.4f}, "
                              f"Q'' {seg['dnqx'][2]:.2f} / {seg['dnqy'][2]:.2f}, slip length "
                              f"{seg['slippage_length']:.2f} m, beta exit "
                              f"{seg['betx'][1]:.2f} / {seg['bety'][1]:.2f} m, share {seg['share']:.4f}, "
                              f"zeta shift {seg['zeta_shift'] * 1e6:.3f} um"
                              f"{', RF' if seg['rf'] else ''}")

                # 2. Environment Management
                # Each rank manages its own local Environment/Line
                self.map_names = [f'ring_map_{k}' for k in range(len(self.map_segments))]
                no_excit = []
                for name, m in zip(names, maps):
                    self.env.elements[name] = m
                    # Optics for twiss and bunch generation: RF and energy
                    # loss kept (closed orbit), no damping, no excitation
                    no_excit.append(m.copy())
                    if isinstance(m, xt.LineSegmentMap):
                        no_excit[-1].gauss_noise_matrix = 0
                        no_excit[-1].damping_factors = np.eye(6)
                        no_excit[-1].energy_increment -= centres.get(name, 0)
                    elif isinstance(m, QuadRadiationLoss):
                        no_excit[-1].cx = no_excit[-1].cy = no_excit[-1].cd = 0

                self.lring = xt.Line(elements=no_excit)
                # Noise flags stay set with a zero matrix; xtrack seeds the
                # particle RNG only for quantum radiation and an unseeded
                # draw never returns (xsuite/xtrack#979)
                self.lring._needs_rng = True
                self.lring.particle_ref = self.line.particle_ref.copy()
                co = self.lring.twiss(method='6d', only_orbit=True)
                for i, m in enumerate(maps):
                    if isinstance(m, QuadRadiationLoss):
                        for f in ('x', 'px', 'y', 'py', 'delta'):
                            setattr(m, f'{f}_co', co[f][i])

                tw_map = self.lring.twiss4d()
                if self.rank == 0:
                    print(f"   Map twiss: q {tw_map.qx:.5f} / {tw_map.qy:.5f}, Q' {tw_map.dqx:.4f} / "
                          f"{tw_map.dqy:.4f}, beta start {tw_map.betx[0]:.2f} / {tw_map.bety[0]:.2f} m")

                if self.ramp or not self.dispersion:
                    # Along the cycle they depend on the energy through
                    # the closed orbit; without dispersion the map is
                    # uncoupled on purpose and they would couple it
                    if self.rank == 0:
                        print("   Map segment matrices: off "
                              f"({'ramp' if self.ramp else 'no dispersion'})")
                else:
                    names = self._segment_linear(maps, names)

                # 3. Final Line Definition
                self.line_map = self.env.new_line(name='line_map', components=names)
                self.line_map._needs_rng = True  # xsuite/xtrack#979
                self.line_map.particle_ref = self.line.particle_ref.copy()

                # Build the tracker for the map on the appropriate hardware context
                context = self.context2 if self.kernel != 'cpu' else self.context
                self.line_map.build_tracker(_context=context)

                if self.rank == 0:
                    print("✓ LineSegmentMap created and tracker built successfully.")

            except Exception as e:
                print(f"❌ Error in _set_map on Rank {self.rank}: {e}")
                raise RuntimeError(f"Map construction failed: {e}")

        # Ensure all ranks finished building their map trackers before returning
        comm.Barrier()

    def _set_coupling_noise(self):
        """Lattice: the vertical source of the table coupling, as on the map, at the map point.

        Inserted last: line.twiss (matched bunch, space charge, IBS) would track through the
        random kicks, and xpart refuses a frozen LineSegmentMap when it matches the bunch.
        """
        noise = xt.LineSegmentMap(length=0, qx=0, qy=0, betx=self.betax, bety=self.betay,
                                  gauss_noise_ampl_py=self.coupling_noise_ampl_py)
        self.line.discard_tracker()
        self.line.insert_element(name='coupling_noise', element=noise, index=self.index)
        self.line._needs_rng = True  # xsuite/xtrack#979
        if self.ramp:
            self.line['coupling_noise'].gauss_noise_matrix[3, 3] = self._follow(
                self.line, 'fun_coupling_noise', self.coupling_noise_ampl_py * self.ramp_scale**2.5)
        self.line.build_tracker(_context=self.context2 if self.kernel != 'cpu' else self.context)
        if self.rank == 0:
            print(f'✓ Coupling noise on the lattice: py {self.coupling_noise_ampl_py:.3e} at {self.Etot/1e9:g} GeV '
                  f'(coupling {self.coupling})')

    #@timeit
    def _set_ibs(self):
        """
        Set up intrabeam scattering for MPI.
        Ensures the communicator is passed for rank-to-rank growth rate calculation.
        """
        if not self.ibs:
            if self.rank == 0:
                print('No intrabeam scattering')
            return

        # adapt if IBS calculations and MPI reductions require CPU context
        tracking_context = self.context2 

        try:
            # --- Step 1: Lattice Mode IBS ---
            self.line.build_tracker(_context=tracking_context)
            
            # Initialize the kick WITHOUT 'communicator' in the constructor.
            # One random stream per rank from the run seed; the trailing 1
            # keeps it apart from the global stream seeded with [seed, rank].
            if self.seed is None:
                raise RuntimeError("IBS needs a run seed (runs before v22.17 have none)")
            if self.ibs_formalism == 'kinetic':
                # xfields 0.25.8 to 0.28.0: the kinetic coefficients use the beam size
                # at the kick point in place of sigma_x(s) sigma_y(s) in the ring
                # integrals, so they depend on the kick point (xfields issue 232).
                raise RuntimeError("IBS formalism 'kinetic' is refused: kick-point dependent")
            ibs_kick = make_kick(self.ibs_formalism, self.n_slices_ibs, np.random.default_rng(
                np.random.SeedSequence([self.seed, self.rank, 1])))
            self.ibs_kick = ibs_kick

            # FAITHFUL MPI ATTACHMENT: Set property after initialization
            if self.size > 1:
                ibs_kick.communicator = comm

            self.line.configure_radiation(model=None)
            self.line.configure_intrabeam_scattering(
                element=ibs_kick,
                name="ibskick",
                index=self.index,
                update_every=1
            )
            self.line.configure_radiation(model=self._radiation_model())

            if self.rank == 0:
                print(f'✓ IBS configured with lattice (formalism: {self.ibs_formalism})')

            # --- Step 2: Map Mode IBS ---
            if self.origin == 'map':
                # The map holds the kick configured above: only that one has the lattice Twiss.
                # Between the segments at the kick point, as on the lattice
                self.line_map.discard_tracker()
                self.line_map.insert('ibskick', at=0.0, from_anchor='start',
                                     from_=self.map_first[self.map_kick_segment])

                self.line_map.particle_ref = self.line.particle_ref.copy()
                
                # Build map tracker
                self.line_map.build_tracker(_context=tracking_context)

                if self.rank == 0:
                    print(f'✓ IBS kick applied to map on {tracking_context.__class__.__name__}')

        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to configure IBS: {e}")

        # --- Step 3: Finalize and RNG ---
        if self.origin == 'map':
            try:
                # Important: Collective elements often need RNG for the kicks
                self.line_map.configure_tracker(_context=tracking_context)
                if not hasattr(self.line_map, 'xt_rng'):
                    self.line_map.build_kernels() # Ensure RNG is initialized
            except Exception as e:
                if self.rank == 0: print(f"⚠️ Note on RNG: {e}")

    #@timeit
    def _set_space_charge(self):
        """
        Install frozen BiGaussian space charge on the lattice line (v62, new).
        Distributes num_spacecharge_interactions SpaceChargeBiGaussian elements
        around the ring using local Twiss optics. Requires origin='lattice'.
        MPI: all ranks install identical SC elements (each rank holds its own line replica).
        Must be called after _set_ibs() so the line is fully configured before the final
        tracker rebuild here.
        """
        if not self.space_charge:
            if self.rank == 0:
                print('No space charge')
            return

        if self.origin != 'lattice':
            raise ValueError(
                "space_charge=True requires origin='lattice'. "
                "Frozen SC elements need the full ring for kick distribution; "
                "LineSegmentMap (origin='map') is incompatible."
            )

        try:
            # install_spacecharge_frozen uses uniformly-spaced s positions and splits
            # drifts at those positions to insert SC elements. Some Teapot inter-slice
            # drifts are ~0 length; a split there produces a negative sub-drift and
            # raises AssertionError. Fix: place SC elements at midpoints of long drifts
            # (> 1 mm) only, using the s_spacecharge parameter.
            s_sc = self._safe_sc_positions(self.num_spacecharge_interactions,
                                           min_drift_length=1e-3)
            n_actual = len(s_sc)
            if self.rank == 0 and n_actual != self.num_spacecharge_interactions:
                print(f'  SC: requested {self.num_spacecharge_interactions} positions, '
                      f'using {n_actual} (limited by available long drifts)')

            lprofile = xf.LongitudinalProfileQGaussian(
                number_of_particles=self.Np,
                sigma_z=self.sigmaz,
                z0=0.,
                q_parameter=1.
            )

            # All ranks install identical SC elements; silence workers' internal Twiss output
            with self.silence_worker():
                xf.install_spacecharge_frozen(
                    line=self.line,
                    longitudinal_profile=lprofile,
                    nemitt_x=self.epsnx,
                    nemitt_y=self.epsny,
                    sigma_z=self.sigmaz,
                    s_spacecharge=s_sc
                )

            # Rebuild tracker with SC elements in place
            context = self.context2 if self.kernel != 'cpu' else self.context
            self.line.build_tracker(_context=context)

            comm.Barrier()

            if self.rank == 0:
                print(f'✓ Frozen BiGaussian space charge installed ({n_actual} interactions, safe positions)')

        except Exception as e:
            raise RuntimeError(f'❌ [Rank {self.rank}] Failed to configure space charge: {e}') from e

    def _safe_sc_positions(self, n_target, min_drift_length=1e-3):
        """
        Return n_target s-positions for SC element insertion, placed at midpoints
        of Drift elements with length >= min_drift_length. This avoids the
        AssertionError from install_spacecharge_frozen when it tries to split a
        near-zero-length Teapot inter-slice drift.
        Returns approximately n_target positions spaced uniformly among safe drifts.
        """
        s_starts = np.array(self.line.get_s_elements())
        safe_mids = []
        for i, (name, el) in enumerate(zip(self.line.element_names, self.line.elements)):
            if isinstance(el, xt.Drift) and el.length >= min_drift_length:
                safe_mids.append(float(s_starts[i] + el.length / 2.0))

        if len(safe_mids) == 0:
            raise RuntimeError('No drifts longer than min_drift_length found — cannot place SC elements')

        safe_mids = sorted(safe_mids)
        n_safe = len(safe_mids)

        # Exclude positions within 1m of ring end to avoid boundary indexing issues
        C = self.line.get_length()
        safe_mids = [s for s in safe_mids if s < C - 1.0]
        n_safe = len(safe_mids)

        if n_safe == 0:
            raise RuntimeError('No safe drift positions found after boundary filtering')

        if n_safe <= n_target:
            return np.array(safe_mids)  # use all available safe positions

        # Select n_target positions distributed uniformly across safe_mids
        indices = np.round(np.linspace(0, n_safe - 1, n_target)).astype(int)
        return np.array([safe_mids[i] for i in indices])

    #@timeit
    def _set_bunch(self):
        """
        Modified for MPI: Rank 0 generates the full bunch and broadcasts it.
        This ensures all ranks start with an identical global distribution.
        """
        if self.rank == 0:
            print(f'Horizontal emittance: {self.epsnx} m')
            print(f'Vertical emittance: {self.epsny} m')

        # Step 1: Generate particles on Rank 0
        if self.rank == 0:
            try:
                # 1.1 Generate random distributions locally. Own stream:
                # xtrack draws from the global one during setup, a
                # different number of times per origin, so the same
                # seed must not depend on it to give the same bunch.
                rng = np.random.default_rng(
                    None if self.seed is None else [self.seed, 0, 2])
                x_norm = rng.standard_normal(self.n_macroparticles)
                px_norm = rng.standard_normal(self.n_macroparticles)
                y_norm = rng.standard_normal(self.n_macroparticles)
                py_norm = rng.standard_normal(self.n_macroparticles)
                zeta_norm = rng.standard_normal(self.n_macroparticles)
                delta_norm = rng.standard_normal(self.n_macroparticles)

                # 1.2 Select line for generation
                gen_line = self.lring if (self.origin == 'map' and hasattr(self, 'lring')) else self.line

                # 1.3 Generate matched or unmatched bunch. The physical
                # injected bunch is the linac bunch after the transfer
                # lines, unmatched to the booster ('unmatched'; the
                # injection point and transfer-line optics are not
                # modelled). 'matched' is the idealised start.
                if self.bunch in ('matched', 'equilibrium'):
                    # Matched at the line start with the 6d W matrix,
                    # alpha_s included (xpart linear matching builds an
                    # upright ellipse, mismatched where alpha_s != 0, as
                    # at the lattice start). sigma_z is the bunch length
                    # at the synchrotron waist: gemitt = sigma_z^2 gamma_s,
                    # the same on every origin. The lattice has no radiation
                    # yet: its closed orbit and W (RF phase at phi_s) come
                    # from the twiss with mean radiation.
                    if self.origin == 'lattice':
                        W = self.W_rad
                        co = xt.Particles.from_dict(self.co_rad)
                    else:
                        tw = gen_line.twiss()
                        W = tw.W_matrix[0]
                        co = tw.particle_on_co.copy()
                    gemitt_zeta = self.sigmaz**2 * (W[5, 4]**2 + W[5, 5]**2)
                    ref = gen_line.particle_ref
                    self.particles = gen_line.build_particles(
                        _context=self.context,
                        particle_on_co=co,
                        W_matrix=W,
                        x_norm=x_norm, px_norm=px_norm,
                        y_norm=y_norm, py_norm=py_norm,
                        zeta_norm=zeta_norm, pzeta_norm=delta_norm,
                        nemitt_x=self.epsnx, nemitt_y=self.epsny,
                        nemitt_zeta=(gemitt_zeta * ref.beta0[0]
                                     * ref.gamma0[0]),
                        weight=self.Np / self.n_macroparticles
                    )
                    if self.bunch == 'equilibrium':
                        self._equilibrium_zeta(ndtr(zeta_norm))
                else:
                    self.particles = gen_line.build_particles(
                        _context=self.context,
                        particle_ref=gen_line.particle_ref,
                        zeta=self.sigmaz * zeta_norm,
                        delta=self.sigmae * delta_norm,
                        x_norm=x_norm, px_norm=px_norm,
                        y_norm=y_norm, py_norm=py_norm,
                        nemitt_x=self.epsnx, nemitt_y=self.epsny,
                        weight=self.Np / self.n_macroparticles
                    )

                # 1.4 Injection errors on top of the start: coherent
                # zeta offset A sigma_z, delta offset A sigma_delta
                # (configured values, the same for every seed)
                if self.jitter_l:
                    self.particles.zeta += self.jitter_l_amplitude * self.sigmaz
                if self.jitter_d:
                    self.particles.update_delta(
                        self.particles.delta + self.jitter_d_amplitude * self.sigmae)
                # 1.5 Transverse jitter: centroid at x_norm = y_norm = A, the
                # same action A^2 eps / 2 on map and lattice (KNOWN_ISSUES 21)
                if self.jitter_t:
                    ref, off = (gen_line.build_particles(
                        _context=self.context, particle_ref=gen_line.particle_ref,
                        x_norm=a, px_norm=0.0, y_norm=a, py_norm=0.0,
                        nemitt_x=self.epsnx, nemitt_y=self.epsny)
                        for a in (0.0, self.jitter_t_amplitude))
                    for k in ('x', 'px', 'y', 'py'):
                        getattr(self.particles, k)[:] += getattr(off, k)[0] - getattr(ref, k)[0]

            except Exception as e:
                raise RuntimeError(f"❌ Failed to generate bunch on Rank 0: {e}")
        else:
            self.particles = None

        # --- STEP 2: Broadcast the Bunch ---
        # Note: We broadcast the particle dictionary/state
        if self.rank == 0:
            part_dict = self.particles.to_dict()
        else:
            part_dict = None

        part_dict = comm.bcast(part_dict, root=0)

        # Workers rebuild the full bunch object
        if self.rank != 0:
            self.particles = xp.Particles.from_dict(part_dict, _context=self.context)

        # --- STEP 3: Initial Visualization (Rank 0 ONLY) ---
        if self.rank == 0:
            try:
                os.makedirs(os.path.join(self.fig_directory, "phase_space"), exist_ok=True)
                plot = xplt.PhaseSpacePlot(self.particles)
                plot.fig.suptitle("Initial Particle Distribution")
                plot_file = os.path.join(self.fig_directory, "phase_space/initial_distribution.png")
                plt.tight_layout()
                plt.savefig(plot_file, dpi=300, bbox_inches='tight')
                plt.close()
                print('✓ Initial bunch synchronized and plot saved.')
            except Exception as e:
                print(f"⚠️ Warning: Plotting failed: {e}")

        comm.Barrier()

    #@timeit
    def _set_wake(self):
        """Set up wake field with MPI-aware collective communication"""
        # Window fixed by the matched bunch length, the same for every seed
        # and macroparticle count (KNOWN_ISSUES 42). Particles outside get
        # no wake or damper kick: f_out_window records them per turn.
        # Without wake and damper there is no window: f_out_window stays 0
        half = (self.n_slices_wake * self.wake_dz / 2
                if self.wake or self.transverse_damper else np.inf)
        self.initial_cut_head_z, self.initial_cut_tail_z = half, -half

        if self.wake:
            if self.rank == 0:
                if not os.path.exists(self.wakefile):
                    raise FileNotFoundError(f"Wake file not found: {self.wakefile}")
                print(f'Loading wake field from {os.path.basename(self.wakefile)}')
                wake_df = read_wake_table(self.wakefile)
                # Local components kick once, the rest at the n points
                tables = wake_tables(wake_df, read_wake_table(self.wake_local)
                                     if self.wake_local else None)
                # Table weighted to <beta>, kick at beta of its point
                # (KNOWN_ISSUES 12); weight of the point (KNOWN_ISSUES 46)
                avg = beta_avg(self.wakefile)
                for p in self.wake_points:
                    p['scale'] = [p['weight'], *(p['weight'] * a / b
                                                 for a, b in zip(avg, p['beta']))]
                    print(f"   Wake kick at {p['name']}: s {p['s']:.2f} m, weight {p['weight']:.6f}"
                          f"{', local table' if p['local'] else ''}, beta {p['beta'][0]:.3f} / "
                          f"{p['beta'][1]:.3f} m (<beta> {avg[0]:.3f} / {avg[1]:.3f} m, factors "
                          f"{p['scale'][1]:.4f} / {p['scale'][2]:.4f}), D_x {p['dx']:.4f} m")
                if not getattr(self, 'is_resumed', False):
                    self._rewrite_output(self._record_wake_points)
            else:
                tables = None
            tables = comm.bcast(tables, root=0)
            self.wake_points = comm.bcast(self.wake_points, root=0)

            columns = (WAKE_COLUMNS if self.wake_columns == 'all'
                       else tuple(self.wake_columns.split('+')))

            # Step 6: Apply to active lines
            target_lines = []
            if self.origin == 'map': target_lines.append(self.line_map)
            elif self.origin == 'lattice': target_lines.append(self.line)

            for l in target_lines:
                l.discard_tracker()
                for k, p in enumerate(self.wake_points):
                    wf_xw = xw.WakeFromTable(
                        scaled_wake(tables[p['local']], p['scale']), list(columns))
                    wf_xw.configure_for_tracking(
                        zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
                        num_slices=self.n_slices_wake
                    )
                    # One bunch over all ranks (KNOWN_ISSUES 9)
                    sum_slices_over_ranks(wf_xw._wake_tracker.slicer, comm)
                    name = ('wake_field' if len(self.wake_points) == 1
                            else 'wake_field_local' if p['local'] else f'wake_field_{k}')
                    if p['name'] == '_end_point':
                        self._append_collective(l, wf_xw, name,
                                                transverse=len(columns) > 1)
                    else:
                        self._insert_collective(l, wf_xw, name, p,
                                                transverse=len(columns) > 1)
                context = self.context2 if self.kernel != 'cpu' else self.context
                l.build_tracker(_context=context)

            if self.rank == 0:
                print(f'✓ Wake field configured, columns {", ".join(columns)} ({self.n_slices_wake} slices over '
                      f'[{self.initial_cut_tail_z * 1e3:.2f}, {self.initial_cut_head_z * 1e3:.2f}] mm, '
                      f'width {self.wake_dz * 1e6:.2f} um = {self.wake_dz / self.sigmaz:.3g} sigma_z, '
                      f'summed over {self.size} ranks, {len(self.wake_points)} kick(s) per turn)')
        else:
            if self.rank == 0: print('No wake field')

    def _equilibrium_zeta(self, uniform):
        """Replace zeta by the equilibrium line density with the wake
        (Haissinski, KNOWN_ISSUES 44); delta and the transverse
        coordinates stay those of the matched bunch."""
        wake_df = None
        if self.wake:
            wake_df = read_wake_table(self.wakefile)[['time', 'longitudinal']]
        ref = self.line.particle_ref
        z, lam = haissinski.solve(self.Np if self.wake else 0, wake_df, ref,
                                  self.Vtot, self.U0, self.freq,
                                  self._map_lag(), self.sigmaz)
        self.particles.zeta[:] = haissinski.sample(z, lam, uniform)
        mean = (z * lam).sum() / lam.sum()
        rms = np.sqrt(((z - mean) ** 2 * lam).sum() / lam.sum())
        print(f'   Equilibrium start: mean zeta {mean * 1e3:.3f} mm, '
              f'rms {rms * 1e3:.3f} mm (matched {self.sigmaz * 1e3:.3f} mm)')

    def _append_collective(self, line, element, name, transverse):
        """Append a collective element at the line end. On the map, a
        transverse one goes inside the ChromaticFrame pair, so it kicks
        with the lattice optics at the particle delta (KNOWN_ISSUES
        36)."""
        if self.origin != 'map' or not transverse:
            line.append_element(element, name)
            return
        if 'chromatic_frame_out' not in line.element_names:
            for sign, end in ((1, 'in'), (-1, 'out')):
                line.append_element(chromatic_frame(
                    **self.chromatic_frame, sign=sign),
                    f'chromatic_frame_{end}')
            if self.rank == 0:
                print('   ChromaticFrame pair around the transverse '
                      'collective elements (KNOWN_ISSUES 36)')
        out = line.element_names[-1]
        line.element_names = line.element_names[:-1]
        line.append_element(element, name)
        line.append_element(line.env.elements[out], out)

    def _record_wake_points(self, h5):
        """Wake kick points of the run in inputs/wake_kick_points."""
        g = h5['inputs'].create_group('wake_kick_points')
        g.create_dataset('name', data=np.array(
            [p['name'] for p in self.wake_points], dtype='S'))
        for key, value in (
                ('s', 's'), ('weight', 'weight'), ('local', 'local'), ('dx', 'dx'),
                ('beta_x', lambda p: p['beta'][0]), ('beta_y', lambda p: p['beta'][1])):
            g.create_dataset(key, data=[
                value(p) if callable(value) else p[value] for p in self.wake_points])

    def _insert_collective(self, line, element, name, point, transverse):
        """Insert a collective element at a wake kick point inside the
        line: before the lattice element of the point, or between the
        map segments cut there, a transverse one in a ChromaticFrame
        pair of its own with the lattice optics of the point
        (KNOWN_ISSUES 36, 46)."""
        new = [(name, element)]
        if self.origin == 'map':
            before = self.map_first[self.map_cut_indices.index(point['index'])]
            if transverse:
                frames = [(f'{name}_frame_{end}', chromatic_frame(
                    **point['frame'], sign=sign)) for sign, end in ((1, 'in'), (-1, 'out'))]
                new = [frames[0], *new, frames[1]]
        else:
            before = point['name']
        for n, e in new:
            line.append_element(e, n)
        names = list(line.element_names[:-len(new)])
        at = names.index(before)
        line.element_names = names[:at] + [n for n, _ in new] + names[at:]
        if self.origin == 'lattice' and at <= self.index:
            # The IBS kick and the coupling noise go in by index later
            self.index += len(new)

    #@timeit
    def _set_transverse_damper(self):
        """Transverse damper on the centroid of the bunch on all ranks."""
        if not self.transverse_damper:
            if self.rank == 0:
                print('No transverse damper')
            return

        try:
            t_damper = BunchDamper(
                comm,
                gain_x=self.damping_time,
                gain_y=self.damping_time,
                zeta_range=[self.initial_cut_tail_z, self.initial_cut_head_z],
                num_slices=self.n_slices_wake,
            )

            # Step 2: Determine which line to update
            active_line = self.line_map if self.origin == 'map' else self.line

            # Step 3: Apply to the tracker
            # We discard the existing tracker to inject the new collective element
            active_line.discard_tracker()
            self._append_collective(active_line, t_damper,
                                    'transverse_damper', transverse=True)
            
            # Step 4: Rebuild on the correct hardware (CPU/GPU)
            context = self.context2 if self.kernel != 'cpu' else self.context
            active_line.build_tracker(_context=context)

            if self.rank == 0:
                print(f'✓ Transverse damper on the bunch centroid over {self.size} ranks')

        except Exception as e:
            raise RuntimeError(f"❌ Failed to configure transverse damper on Rank {self.rank}\n   Error: {e}")

    def _radiation_model(self):
        """Radiation model of the lattice: quantum excitation only with gaussian_noise."""
        return 'quantum' if self.gaussian_noise else 'mean'

    #@timeit
    def _set_radiation(self):
        """
        Modified for MPI: Configures quantum radiation on all ranks.
        Ensures trackers are built on the correct context before application.
        """
        try:
            # Step 1: Identify the active line based on origin
            active_line = self.line_map if self.origin == 'map' else self.line

            # Step 2: Ensure the tracker is built on the correct MPI-rank context
            # (Context was defined during class initialization: self.context or self.context2)
            context = self.context2 if self.kernel != 'cpu' else self.context
            
            if not active_line.tracker:
                if self.rank == 0:
                    print(f"Building tracker for radiation on {self.kernel.upper()}...")
                active_line.build_tracker(_context=context)

            # On all ranks; quantum only with gaussian_noise (the map's noise is
            # its gauss_noise_matrix, set from the same flag)
            model = self._radiation_model()
            active_line.configure_radiation(model=model)

            if self.rank == 0:
                print(f'✓ Radiation configured (model={model}) for {self.origin} origin')

        except AttributeError as e:
            raise RuntimeError(f"❌ Failed to configure radiation: {self.origin} line not initialized\n Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Radiation configuration error: {e}") from e

    #@timeit
    def _compute_statistics(self, monitor, chunk_size):
        """
        Computes statistics for the current chunk, including tunes.
        """
        n_part = monitor.x.shape[0]  # Number of particles
        # Slice to chunk_size — the pre-allocated monitor may be larger than the actual tracked
        # turns (last chunk when n_turns % chunk_size != 0), so only use the valid portion.
        # np.asarray keeps these as VIEWS into the monitor buffer (no copy on CPU context).
        mx  = np.asarray(monitor.x[:,  :chunk_size])
        mpx = np.asarray(monitor.px[:, :chunk_size])
        my  = np.asarray(monitor.y[:,  :chunk_size])
        mpy = np.asarray(monitor.py[:, :chunk_size])
        mz  = np.asarray(monitor.zeta[:, :chunk_size])
        md  = np.asarray(monitor.delta[:, :chunk_size])

        # Raw per-turn moment sums computed with einsum, which performs a FUSED reduction:
        # it never materializes the (n_part x chunk) product arrays. This is the critical
        # memory fix — building mx*mx, mx*mpx, (mx-mean)**2 (np.std), mz**2 (emit_s) etc.
        # as full arrays spikes memory by O(n_part x chunk) on top of the ~38-field monitor
        # and OOMs the node at chunk>=100 with wake+IBS. All per-rank stats below are derived
        # from these length-chunk sums; the MPI combine re-pools the same sums exactly.
        # Lost particles leave the sums: the monitor keeps rows for them (state 0).
        alive_t = np.asarray(monitor.state[:, :chunk_size]) > 0
        w = alive_t.astype(float)
        n = w.sum(axis=0)
        s1 = lambda a: np.einsum('ij,ij->j', a, w)
        ein = lambda a, b: np.einsum('ij,ij,ij->j', a, b, w)
        S1x, S1px = s1(mx), s1(mpx)
        S1y, S1py = s1(my), s1(mpy)
        S1z, S1d  = s1(mz), s1(md)
        S2x, S2px, Sxpx = ein(mx, mx), ein(mpx, mpx), ein(mx, mpx)
        S2y, S2py, Sypy = ein(my, my), ein(mpy, mpy), ein(my, mpy)
        S2z, S2d        = ein(mz, mz), ein(md, md)
        out = mz < self.initial_cut_tail_z   # boolean: 1 byte per particle-turn
        out |= mz > self.initial_cut_head_z
        out &= alive_t
        n_out = np.count_nonzero(out, axis=0)
        del out

        with np.errstate(invalid='ignore', divide='ignore'):   # NaN on turns with no particle left
            mean_x, mean_px = S1x / n, S1px / n
            mean_y, mean_py = S1y / n, S1py / n
            mean_z, mean_d  = S1z / n, S1d / n
            cov_xx, cov_pp, cov_xp = S2x / n - mean_x**2, S2px / n - mean_px**2, Sxpx / n - mean_x * mean_px
            cov_yy, cov_qq, cov_yq = S2y / n - mean_y**2, S2py / n - mean_py**2, Sypy / n - mean_y * mean_py
            cov_zz, cov_dd  = S2z / n - mean_z**2, S2d / n - mean_d**2
        clip = lambda a: np.sqrt(np.clip(a, 0.0, None))
        emit_x = clip(cov_xx * cov_pp - cov_xp**2)
        emit_y = clip(cov_yy * cov_qq - cov_yq**2)
        # beta gamma of each turn, from a particle alive at the end of the chunk: the reference energy changes
        # during a ramp (EnergyProgram), so the normalised emittance needs it turn by turn. NaN when none is alive.
        alive = np.flatnonzero(np.asarray(monitor.state[:, chunk_size - 1]) > 0) if n_part else []
        bg = (np.asarray(monitor.beta0[alive[0], :chunk_size]) * np.asarray(monitor.gamma0[alive[0], :chunk_size])
              if len(alive) else np.full(chunk_size, np.nan))
        stats = {
            "mean_x": mean_x, "mean_px": mean_px,
            "mean_y": mean_y, "mean_py": mean_py, "mean_z": mean_z,
            "sigma_x": clip(cov_xx), "sigma_y": clip(cov_yy),
            "sigma_z": clip(cov_zz), "sigma_e": clip(cov_dd),
            "emit_x": emit_x, "emit_y": emit_y,
            "emit_nx": emit_x * np.where(np.isnan(bg), self.gamma, bg),
            "emit_ny": emit_y * np.where(np.isnan(bg), self.gamma, bg),
            "_bg": bg,
            "emit_s": 0.5 * (cov_zz / self.beta_s + self.beta_s * cov_dd),
        }

        # Per-particle tunes (NAFF) — optional and expensive: one get_tune() call per
        # sampled particle per plane per chunk. Disable with compute_tunes=False (the
        # qx/qy keys are then simply absent and all downstream code skips them). Tunes are
        # only meaningful when chunk_size spans enough turns to resolve the frequency.
        if getattr(self, 'compute_tunes', True):
            self.n_sample = min(1000, n_part)  # cap the tune sample
            # Same particles in every chunk: a run-fixed sample (42 for runs created before v22.17, unseeded)
            rng = np.random.default_rng(seed=self.seed if self.seed is not None else 42)
            selected_indices = rng.choice(n_part, size=self.n_sample, replace=False)
            x_sample = np.array(mx[selected_indices, :])  # small: n_sample x chunk
            y_sample = np.array(my[selected_indices, :])
            # No tune for a particle lost in the chunk: its rows are not
            # recorded from the loss on (KNOWN_ISSUES 48).
            kept = alive_t[selected_indices].all(axis=1)
            _qx = np.full((self.n_sample, chunk_size), np.nan)
            _qy = np.full((self.n_sample, chunk_size), np.nan)
            for ii in np.flatnonzero(kept):
                _qx[ii] = np.abs(nl.get_tune(x_sample[ii, :]))
                _qy[ii] = np.abs(nl.get_tune(y_sample[ii, :]))
            stats["qx"] = _qx
            stats["qy"] = _qy

        # MPI pooling accumulators: the raw per-turn moment sums above. _combine_statistics
        # sums these across ranks to reconstruct the EXACT global sigmas/emittances/means,
        # instead of averaging per-rank RMS values (only approximate; collapses to
        # raw/num_ranks if any rank is empty). _acc_n (particles alive) and the Σ arrays
        # are 1-D per-turn series.
        stats.update({
            '_acc_n':    n,
            '_acc_S1x':  S1x,  '_acc_S2x':  S2x,
            '_acc_S1px': S1px, '_acc_S2px': S2px, '_acc_Sxpx': Sxpx,
            '_acc_S1y':  S1y,  '_acc_S2y':  S2y,
            '_acc_S1py': S1py, '_acc_S2py': S2py, '_acc_Sypy': Sypy,
            '_acc_S1z':  S1z,  '_acc_S2z':  S2z,
            '_acc_S1d':  S1d,  '_acc_S2d':  S2d,
            '_acc_nout': n_out,
        })

        # v61: transverse cross-moments for TMCI analysis
        # mom_x[t, 0] = <x>(t),  mom_x[t, ii] = <x * (z-<z>)^ii>(t)
        if self.compute_moments:
            max_order = self.max_mom_order
            mom_x_chunk = np.zeros((chunk_size, max_order + 1))
            mom_y_chunk = np.zeros((chunk_size, max_order + 1))
            for t in range(chunk_size):   # rows stay 0 when no particle is left (weight 0)
                a = alive_t[:, t]
                if not a.any():
                    continue
                x_t = mx[a, t]
                y_t = my[a, t]
                z_t = mz[a, t]
                z_c = z_t - np.mean(z_t)
                mom_x_chunk[t, 0] = np.mean(x_t)
                mom_y_chunk[t, 0] = np.mean(y_t)
                z_pow = z_c.copy()
                for ii in range(1, max_order + 1):
                    mom_x_chunk[t, ii] = np.mean(x_t * z_pow)
                    mom_y_chunk[t, ii] = np.mean(y_t * z_pow)
                    z_pow *= z_c
            stats['mom_x'] = mom_x_chunk  # shape (n_turns_chunk, max_order+1)
            stats['mom_y'] = mom_y_chunk

        return stats

    def _rewrite_output(self, edit):
        """Apply edit(h5 file) to a copy of the output file, then put the
        copy in its place: a kill leaves the old file or the new one."""
        tmp = self.output_statistics_file + ".tmp"
        shutil.copy2(self.output_statistics_file, tmp)
        with h5py.File(tmp, "a") as f:
            edit(f)
        with open(tmp, "rb") as f:
            os.fsync(f.fileno())
        os.replace(tmp, self.output_statistics_file)

    def _append_turns(self, stats, ps, t1, t2):
        """Append turns [t1, t2) to the output file (Rank 0).

        stats: combined statistics of the turns; ps: phase space samples
        of the turns below n_phasespace_turns. Each dataset records its
        turn axis, so the file can be cut back to a checkpoint turn.
        """
        def append(group, name, data, axis, **attrs):
            data = np.asarray(data)
            if name not in group:
                shape = list(data.shape)
                shape[axis] = None
                d = group.create_dataset(name, data=data, maxshape=tuple(shape), chunks=True,
                                         compression="gzip", compression_opts=4)
                d.attrs.update(turn_axis=axis, **attrs)
                return
            d = group[name]
            n = d.shape[axis]
            d.resize(n + data.shape[axis], axis=axis)
            index = [slice(None)] * d.ndim
            index[axis] = slice(n, None)
            d[tuple(index)] = data

        def edit(f):
            written = int(f.attrs["turns_written"])
            if written != t1:
                raise RuntimeError(f"output file holds {written} turns, appending from turn {t1}")
            append(f, "turn", np.arange(t1, t2, dtype="i4"), 0)
            bunch = f.require_group("bunch")
            for name, data in stats.items():
                if name in ('qx', 'qy', 'mom_x', 'mom_y'):
                    continue
                units = '[m]' if any(x in name for x in ["mean", "sigma", "eps", "delta"]) else 'N/A'
                extra = {'beta_s': self.beta_s} if name == 'emit_s' else {}
                append(bunch, name, np.atleast_1d(data).astype('f4'), 0,
                       Units=units, Description=name.replace('_', ' ').capitalize(), **extra)
            for name in ('qx', 'qy'):   # (n_sample, turns)
                if name in stats:
                    append(f.require_group("tunes"), name, np.atleast_2d(stats[name]).astype('f4'), 1)
            for name in ('mom_x', 'mom_y'):   # (turns, max_order + 1)
                if name in stats:
                    append(f.require_group("moments"), name, np.asarray(stats[name], dtype='f4'), 0)
            for name, data in ps.items():   # (turns, n_sample)
                append(f.require_group("phase_space"), name, data, 0)
            f.attrs["turns_written"] = t2

        self._rewrite_output(edit)

    def _truncate_turns(self, turn):
        """Cut the output file back to the turns below turn (Rank 0): the
        turns written after the checkpoint a run resumes from."""
        def edit(f):
            written = int(f.attrs["turns_written"])
            if written < turn:
                raise RuntimeError(f"output file holds {written} turns, the checkpoint is at turn {turn}")

            def cut(name, d):
                if isinstance(d, h5py.Dataset) and "turn_axis" in d.attrs:
                    axis = int(d.attrs["turn_axis"])
                    d.resize(min(d.shape[axis], turn), axis=axis)
            f.visititems(cut)
            f.attrs["turns_written"] = turn
            index = f["turn"][()] if "turn" in f else np.zeros(0, dtype="i4")
            if not np.array_equal(index, np.arange(turn)):
                raise RuntimeError(f"output file turn index is not 0 to {turn - 1}")

        self._rewrite_output(edit)

    #@timeit
    def _compute_moments(self, bunch, max_x_mom_order, max_y_mom_order):
        """
        Computes transverse moments (mom_x and mom_y) for the given bunch.
        """
        # Initialize moment arrays
        mom_x = np.zeros((max_x_mom_order + 1,))
        mom_y = np.zeros((max_y_mom_order + 1,))

        # Compute z-centered values
        z_centred = bunch.zeta - np.mean(bunch.zeta)

        # Compute x moments
        z_centred_powered = z_centred
        mom_x[0] = np.mean(bunch.x)
        for ii in range(1, max_x_mom_order + 1):
            mom_x[ii] = np.mean(bunch.x * z_centred_powered)
            z_centred_powered *= z_centred

        # Compute y moments
        z_centred_powered = z_centred
        mom_y[0] = np.mean(bunch.y)
        for ii in range(1, max_y_mom_order + 1):
            mom_y[ii] = np.mean(bunch.y * z_centred_powered)
            z_centred_powered *= z_centred

        return mom_x, mom_y
    
    def _gather_stats(self, rank_stats):
        """Statistics of every rank on Rank 0, None on the others.

        Every rank calls it at the same point (a collective). Pickled
        gathers above 2 GB fail with MPI_ERR_ARG, so above 1.5 GB in total
        the ranks pass their statistics through files in the run's data
        folder. An error on any rank propagates: run_simulation then
        aborts all ranks.
        """
        blob = pickle.dumps(rank_stats, protocol=pickle.HIGHEST_PROTOCOL)
        if MPI.COMM_WORLD.allreduce(len(blob), op=MPI.SUM) < 1_500_000_000:
            return MPI.COMM_WORLD.gather(rank_stats, root=0)
        stem = os.path.join(self.data_directory, f"_rankstats_{job_id()}_")
        with open(f"{stem}{self.rank}.pkl", "wb") as f:
            f.write(blob)
        MPI.COMM_WORLD.Barrier()
        result = None
        if self.rank == 0:
            result = []
            for r in range(self.size):
                with open(f"{stem}{r}.pkl", "rb") as f:
                    result.append(pickle.load(f))
        MPI.COMM_WORLD.Barrier()
        os.remove(f"{stem}{self.rank}.pkl")
        return result

    def _track(self, exp_manager=None, start_turn=0, enable_checkpoint=True):
        """
        Track turns start_turn to n_turns in chunks of chunk_size turns,
        the particles split over the MPI ranks by particle_id. Returns the
        last turn tracked: n_turns, or less after a timeout.

        At each checkpoint the turns tracked since the last one go to the
        output file, then the checkpoint is written. A resume cuts the file
        back to its checkpoint turn. On a timeout (exp_manager) the run
        checkpoints and stops at the end of the chunk. Non-finite
        coordinates on any rank stop all ranks after the turns before the
        chunk are written. Any other error on a rank propagates:
        run_simulation then aborts all ranks.
        """
        tracking_context = self.context2 if self.kernel != 'cpu' else self.context
        active_line = self.line_map if self.origin == 'map' else self.line
        if self.rank == 0:
            print(f"Rank 0: Starting {self.origin} tracking on {tracking_context.__class__.__name__}")
            if self.is_resumed:
                self._truncate_turns(start_turn)
        self._mark_progress(start_turn)

        # --- MPI Particle Distribution ---
        total_p = self.n_macroparticles
        p_per_rank = total_p // self.size
        i_start = self.rank * p_per_rank
        i_end = total_p if self.rank == self.size - 1 else (self.rank + 1) * p_per_rank

        # Each rank keeps its own particles only.
        mask = (self.particles.particle_id >= i_start) & (self.particles.particle_id < i_end)
        particles_local = self.particles.filter(mask).copy(_context=tracking_context)
        self.particles = None

        initial_particles = particles_local._num_active_particles
        if initial_particles == 0:
            raise RuntimeError(f"Rank {self.rank} has no particles assigned.")

        # --- Chunked Tracking Loop ---
        start_chunk = start_turn // self.chunk_size
        chunks = range(start_chunk, self.n_chunk)
        if self.rank == 0 and start_chunk > 0:
            print(f"Resuming from chunk {start_chunk} (turn {start_turn})")
        pbar = tqdm(chunks, desc="Tracking", mininterval=1, maxinterval=5) if self.rank == 0 else None

        # Chunks tracked since the last write: statistics of this rank, and
        # phase space samples of Rank 0 for the turns below n_phasespace_turns
        pending = []
        pending_ps = {k: [] for k in ('x', 'px', 'y', 'py', 'zeta', 'delta')}
        written = current_turn = start_turn
        n_sub = min(self.n_phasespace_sample, i_end - i_start)
        ps_idx = np.round(np.linspace(0, i_end - i_start - 1, n_sub)).astype(int)
        checkpointing = exp_manager is not None and enable_checkpoint

        def rank0_flag(get):
            return MPI.COMM_WORLD.bcast(get() if self.rank == 0 else None, root=0)

        # A ParticlesMonitor records the particle_ids in particle_id_range only:
        # each rank records its own slice. Created once and reused: the same
        # object keeps the same kernel, no recompilation per chunk.
        self.monitor = xt.ParticlesMonitor(
            _context=tracking_context,
            start_at_turn=0,
            stop_at_turn=self.chunk_size,
            particle_id_range=(i_start, i_end)
        )

        for i_chunk in chunks:
            t1 = i_chunk * self.chunk_size
            t2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)
            n_turns_chunk = t2 - t1
            t_chunk = time()

            if self.rank == 0:
                pbar.set_description(f"Turns {t1}-{t2}")
                sys.stdout.flush()
            # The last chunk, when shorter, needs its own monitor: a shorter
            # window on the chunk_size monitor scrambles its particle/turn layout.
            if n_turns_chunk == self.chunk_size:
                mon = self.monitor
                # A lost particle is not recorded: without this its rows
                # keep the previous chunk, state above zero (KNOWN_ISSUES 48).
                mon.data.state[:] = 0
                mon.start_at_turn = t1
                mon.stop_at_turn = t2
            else:
                # Released first: two monitors at once overflow the
                # memory at 1e6 particles per rank (CC 576498). The
                # tracker keeps the last monitor in record_last_track.
                self.monitor = mon = None
                active_line.tracker.record_last_track = None
                mon = xt.ParticlesMonitor(
                    _context=tracking_context,
                    start_at_turn=t1,
                    stop_at_turn=t2,
                    particle_id_range=(i_start, i_end),
                )

            # Time-dependent vars only on a ramp: toggling them rebuilds the
            # kernel, and with MPI all ranks then compile into the same build
            # directory at once (seen to hang jobs at the first chunk).
            if self.ramp:
                active_line.enable_time_dependent_vars = True

            with self.silence_worker():
                active_line.track(
                    particles_local,
                    num_turns=n_turns_chunk,
                    turn_by_turn_monitor=mon,
                    with_progress=False
                )
            if self.rank == 0:
                pbar.update(1)
                sys.stdout.flush()

            # Decided on all ranks: the turns before this chunk are written
            # (collective), so a run that blows up keeps its history.
            alive = particles_local.state > 0
            finite = bool(np.all(np.isfinite(particles_local.x[alive])))
            if not MPI.COMM_WORLD.allreduce(finite, op=MPI.LAND):
                self._write_turns(pending, pending_ps, written, current_turn)
                raise RuntimeError(
                    f"Non-finite coordinates in turns {t1}-{t2} "
                    f"(this rank: {not finite}); turns up to "
                    f"{current_turn} written")

            # Statistics on the CPU. An OpenMP context is a second
            # ContextCpu, already in host memory: no move.
            if not isinstance(tracking_context, xo.ContextCpu):
                mon.move(_context=self.context)

            pending.append(self._compute_statistics(mon, n_turns_chunk))
            t_keep = min(n_turns_chunk, self.n_phasespace_turns - t1)
            if self.rank == 0 and t_keep > 0:
                # A lost particle is not recorded: NaN from its loss on
                # (KNOWN_ISSUES 48).
                lost = np.asarray(mon.state[ps_idx, :t_keep]) <= 0
                for k in pending_ps:
                    sample = np.array(getattr(mon, k)[ps_idx, :t_keep], dtype='f4')
                    sample[lost] = np.nan
                    pending_ps[k].append(sample)
            current_turn = t2
            self._mark_progress(current_turn)

            if checkpointing and current_turn < self.n_turns:
                exp_manager.record_chunk(time() - t_chunk)
                stop = rank0_flag(exp_manager.timeout_received)
                if stop or rank0_flag(exp_manager.should_checkpoint):
                    t_write = time()
                    self._write_turns(pending, pending_ps, written, current_turn)
                    written, pending = current_turn, []
                    pending_ps = {k: [] for k in pending_ps}
                    self._checkpoint(exp_manager, particles_local, current_turn,
                                     "interrupted" if stop else "running")
                    exp_manager.record_write(time() - t_write)
                    if stop:
                        if self.rank == 0:
                            print(f"\nTimeout: checkpoint at turn {current_turn}, stopping")
                        break

        self._write_turns(pending, pending_ps, written, current_turn)
        survival = MPI.COMM_WORLD.allreduce(
            np.array([particles_local._num_active_particles, initial_particles]))
        if self.rank == 0:
            pbar.close()
            print(f"Tracking to turn {current_turn}. Survival: "
                  f"{survival[0]}/{survival[1]}")
        return current_turn

    def _mark_progress(self, turn):
        """Write the turn reached for the stall check of the job
        (_resubmit_lib.sh): the start turn when tracking starts, then
        the turn after each chunk. Rank 0."""
        if self.rank == 0:
            with open(f"_experiments/progress_{job_id()}", "w") as f:
                f.write(f"{turn}\n")

    def _write_turns(self, pending, pending_ps, t1, t2):
        """Write turns [t1, t2) from the chunks of every rank (collective).

        No rank returns before Rank 0 has replaced the file: a rank that
        raises next aborts all ranks (KNOWN_ISSUES 45).
        """
        if t2 == t1:
            return
        all_stats = self._gather_stats(self._merge_chunk_stats(pending))
        if self.rank == 0:
            ps = {k: np.concatenate(v, axis=1).T for k, v in pending_ps.items() if v}
            stats = self._combine_statistics(all_stats)
            f_out = np.nanmax(stats.get('f_out_window', [0.0]))
            if f_out > 1e-4 and not getattr(self, '_warned_window', False):
                self._warned_window = True
                print(f"WARNING: {f_out:.1e} of the particles outside the wake window "
                      f"(+-{self.wake_window:g} sigma_z) by turn {t2}: they get no kick "
                      f"(KNOWN_ISSUES 42); bunch/f_out_window per turn")
            self._append_turns(stats, ps, t1, t2)
        MPI.COMM_WORLD.Barrier()

    def _checkpoint(self, exp_manager, particles_local, turn, status):
        """Checkpoint at turn: particles and IBS random states of all
        ranks (collective)."""
        particles = MPI.COMM_WORLD.gather(particles_local.to_dict(), root=0)
        rng = self.ibs_kick.rng.bit_generator.state if self.ibs_kick is not None else None
        rng_states = MPI.COMM_WORLD.gather(rng, root=0)
        if self.rank == 0:
            exp_manager.save_checkpoint(self._merge_particle_dicts(particles), turn,
                                        rng_states if rng is not None else None, self.size)
            exp_manager.update_status(status, turn)

    def _merge_chunk_stats(self, chunk_list):
        """
        Helper to concatenate chunked statistics for a single rank.
        Fixes the 'AttributeError' from the previous run.
        """
        if not chunk_list: return {}
        merged = {}
        for key in chunk_list[0].keys():
            if isinstance(chunk_list[0][key], np.ndarray):
                if key in ('mom_x', 'mom_y'):
                    # shape (n_turns_chunk, max_order+1): concatenate along turns axis
                    axis = 0
                elif chunk_list[0][key].ndim > 1:
                    # qx, qy shape (n_sample, n_turns_chunk): concatenate along turns axis
                    axis = 1
                else:
                    axis = 0
                merged[key] = np.concatenate([c[key] for c in chunk_list], axis=axis)
            else:
                merged[key] = chunk_list[0][key]
        return merged

    def _merge_particle_dicts(self, all_particle_dicts):
        """
        Merge particle dictionaries from all MPI ranks into a single dictionary.

        Used during checkpointing to gather particles from all ranks and save
        them as a single checkpoint that can be restored later.

        Args:
            all_particle_dicts: List of particle dictionaries, one per rank.
                               Each dict contains arrays like 'x', 'px', 'y', 'py', etc.

        Returns:
            Merged dictionary with concatenated arrays.
        """
        if not all_particle_dicts:
            return {}

        # Filter out None entries (in case some ranks had issues)
        valid_dicts = [d for d in all_particle_dicts if d is not None]
        if not valid_dicts:
            return {}

        merged = {}
        for key in valid_dicts[0].keys():
            values = [d[key] for d in valid_dicts if key in d]
            if not values:
                continue

            first_val = values[0]

            # Handle numpy arrays - concatenate along axis 0 (particle axis)
            if isinstance(first_val, np.ndarray):
                merged[key] = np.concatenate(values, axis=0)
            # Handle scalars or other types - keep first value (should be same across ranks)
            else:
                merged[key] = first_val

        return merged

    def _combine_statistics(self, all_stats):
        """
        Combine per-rank statistics into global bunch statistics.

        Sigmas, emittances and means are POOLED from the raw per-rank moment sums
        (_acc_* keys from _compute_statistics): the global covariance matrix is rebuilt
        from Σu / Σu² / Σu·u' summed over all ranks, which is exact regardless of how
        particles are split. The previous implementation averaged per-rank RMS values,
        which (a) is only approximate even when every rank is populated and (b) collapsed
        to raw/num_ranks when worker monitors were empty (see the ParticlesMonitor
        particle_id_range fix). Tunes (qx, qy) are concatenated along the particle axis;
        transverse cross-moments are averaged across the equal-size rank sub-samples.
        """
        combined = {}

        # Tunes -> concatenate over the per-rank particle samples
        for q in ('qx', 'qy'):
            if q in all_stats[0]:
                combined[q] = np.concatenate([s[q] for s in all_stats], axis=0)

        # Transverse cross-moments -> mean over ranks weighted by the particles alive
        for m in ('mom_x', 'mom_y'):
            if m in all_stats[0]:
                with np.errstate(invalid='ignore', divide='ignore'):
                    combined[m] = (sum(s[m] * s['_acc_n'][:, None] for s in all_stats)
                                   / sum(s['_acc_n'] for s in all_stats)[:, None])

        if '_acc_n' in all_stats[0]:
            # --- Exact pooling from raw moment sums ---
            N = sum(s['_acc_n'] for s in all_stats)   # particles alive, per turn
            S = lambda key: sum(s[key] for s in all_stats)  # per-turn sum over ranks

            mean_x  = S('_acc_S1x')  / N
            mean_px = S('_acc_S1px') / N
            mean_y  = S('_acc_S1y')  / N
            mean_py = S('_acc_S1py') / N
            mean_z  = S('_acc_S1z')  / N
            mean_d  = S('_acc_S1d')  / N

            cov_xx = S('_acc_S2x')  / N - mean_x * mean_x
            cov_pp = S('_acc_S2px') / N - mean_px * mean_px
            cov_xp = S('_acc_Sxpx') / N - mean_x * mean_px
            cov_yy = S('_acc_S2y')  / N - mean_y * mean_y
            cov_qq = S('_acc_S2py') / N - mean_py * mean_py
            cov_yq = S('_acc_Sypy') / N - mean_y * mean_py
            cov_zz = S('_acc_S2z')  / N - mean_z * mean_z
            cov_dd = S('_acc_S2d')  / N - mean_d * mean_d

            clip = lambda a: np.sqrt(np.clip(a, 0.0, None))
            emit_x = clip(cov_xx * cov_pp - cov_xp * cov_xp)
            emit_y = clip(cov_yy * cov_qq - cov_yq * cov_yq)
            bgs = [s['_bg'] for s in all_stats if '_bg' in s]   # same on every rank with live particles
            bg = np.fmax.reduce(bgs) if bgs else np.full_like(emit_x, np.nan)
            bg = np.where(np.isnan(bg), self.gamma, bg)

            combined.update({
                'mean_x':  mean_x,  'mean_px': mean_px,
                'mean_y':  mean_y,  'mean_py': mean_py,
                'mean_z':  mean_z,
                'sigma_x': clip(cov_xx), 'sigma_y': clip(cov_yy),
                'sigma_z': clip(cov_zz), 'sigma_e': clip(cov_dd),
                'emit_x':  emit_x,            'emit_y':  emit_y,
                'emit_nx': emit_x * bg, 'emit_ny': emit_y * bg,
                'emit_s':  0.5 * (cov_zz / self.beta_s + self.beta_s * cov_dd),
                'n_alive': N,
                'f_out_window': S('_acc_nout') / N,
            })
        else:
            # Fallback for legacy stats without accumulators: average per-rank values.
            num_ranks = len(all_stats)
            for stat_name in all_stats[0]:
                if stat_name in ('qx', 'qy', 'mom_x', 'mom_y') or stat_name.startswith('_'):
                    continue
                if stat_name.startswith(('mean_', 'sigma_', 'emit_')):
                    combined[stat_name] = np.mean([s[stat_name] for s in all_stats], axis=0)
                elif isinstance(all_stats[0][stat_name], np.ndarray):
                    combined[stat_name] = np.concatenate([s[stat_name] for s in all_stats], axis=0)
                else:
                    combined[stat_name] = sum(s[stat_name] for s in all_stats) / num_ranks
        return combined