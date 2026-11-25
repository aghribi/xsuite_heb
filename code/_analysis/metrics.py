"""Single-bunch metrics of xsuite_heb runs, shared by summarise.py, views.py and the notebooks.

Per run, on the HDF5 data (runio.load_run), computed once by summarise.py and stored in the run summary:
  centroid_spectrum  |FFT| of the order-0 head-tail moment (centroid) on a 5-smooth length
  headtail_spectrum  amplitude-preserving head-tail spectrum, sum over moment orders
  growth_rate        exponential growth of a centroid envelope [1/turn] and its standard error, fit over the
                     growth phase (whole run when there is none)
  centroid_amp       2 sigma of the centroid over the last 5000 turns [m]
  end_start          emittance at the end (last 20 % of turns) over its first-turn value
Per scan, on run summaries (summarise.summary / read_summary):
  betatron_line   true betatron line, measured on the lowest-intensity run in a +-4 Q_s window around the
                  nominal tune (moments/Q_x, Q_y are input values, offset from the tracked tune). The window
                  matters: <x> also carries a line at Q_s (dispersion at the monitor) that a global FFT
                  maximum picks up (R-0004).
  follow_modes    mode 0 and mode -1 lines followed by continuity along the scan, and their merging
  mode0_shift     shift of the followed mode-0 line from the betatron line, in Q_s
  waterfall       head-tail spectrum on the calibrated (f - f_beta)/Q_s axis
  tail_ratio      sigma(N)/sigma(N_ref) turn by turn, averaged over the last 20 % of turns (microwave)
  crossing        scan value where a metric first reaches a level, from either side

The results reproduce compute_fft_abs, _mode0_peak_freq and calibrated_tmci of analysis_tmci.ipynb and
v22_rf_campaign.py at v22.10 (tests/analysis/check_v22.py).
"""
from __future__ import annotations

import numpy as np

SEARCH_QS = 4.0      # half-width of the mode-0 search window [Q_s]
AMP_TURNS = 5000     # turns at the end of the run for the centroid amplitude
TAIL = 0.2           # fraction of turns at the end for tail averages
GROWTH_START = 10.0  # growth phase starts above this factor times the initial envelope
GROWTH_END = 0.1     # and ends at this fraction of the envelope maximum
FOLLOW_QS = 0.5      # half-width of the step from one scan run to the next when following a mode [Q_s]
MERGE_BINS = 5       # lines closer than this [frequency bins] are one line (sidelobes of the unwindowed FFT)
GROWTH_BLOCKS = (100, 10)   # block lengths [turns] of the growth-rate envelope, tried in order


def hamming_length(n: int) -> int:
    """Largest 5-smooth integer <= n (fastest FFT length)."""
    def smooth(x):
        for p in (2, 3, 5):
            while x % p == 0:
                x //= p
        return x == 1
    while n > 0 and not smooth(n):
        n -= 1
    return n


def centroid_spectrum(centroid: np.ndarray) -> np.ndarray:
    """|FFT| of the mean-subtracted centroid on hamming_length(len) turns; frequencies np.fft.rfftfreq(that length)."""
    n = hamming_length(len(centroid))
    return np.abs(np.fft.rfft(centroid[:n] - centroid[:n].mean()))


def headtail_spectrum(mom: np.ndarray, max_order: int = 10, normalise: bool = False):
    """Sum over moment orders of |FFT(sign(m) |m|^(1/(order+1)))|, on a 5-smooth length.

    normalise=True divides each order by its maximum: lines are located, amplitudes are lost
    (not comparable across runs). Returns (spectrum, frequency [1/turn]).
    """
    n = hamming_length(mom.shape[1])
    s = np.zeros(n // 2 + 1)
    for o in range(min(max_order + 1, mom.shape[0])):
        a = np.sign(mom[o, :n]) * np.abs(mom[o, :n]) ** (1.0 / (o + 1))
        amp = np.abs(np.fft.rfft(np.nan_to_num(a)))
        if normalise and amp.max() > 0:
            amp /= amp.max()
        s += amp
    return s, np.fft.rfftfreq(n)


def growth_rate(envelope_source: np.ndarray) -> tuple[float, float, float]:
    """Growth rate [1/turn] of the block maximum of |u|, its standard error, and the block length [turns] of
    the growth phase fitted (0 when none was found).

    Growth phase: from the first block above GROWTH_START times the initial level (first 3 blocks) to the first
    block at GROWTH_END of the maximum, at least 4 blocks (the standard error needs 4); V23_PLAN.md step 8.
    Blocks of 100 turns, then of 10 turns when the growth is too fast for 4 blocks of 100. Without a growth
    phase the fit spans the whole run in blocks of 100 (noise-only or damped runs).
    """
    amp = np.abs(envelope_source)
    whole = None
    for block in GROWTH_BLOCKS:
        nb = len(amp) // block
        if nb < 6:
            break
        env = np.maximum(amp[: nb * block].reshape(nb, block).max(axis=1), 1e-30)
        t = (np.arange(nb) + 0.5) * block
        start = np.flatnonzero(env > GROWTH_START * env[:3].mean())
        end = int(np.argmax(env >= GROWTH_END * env.max()))
        if len(start) and end - start[0] >= 4:
            p, cov = np.polyfit(t[start[0]:end], np.log(env[start[0]:end]), 1, cov=True)
            return float(p[0]), float(np.sqrt(cov[0, 0])), float(block)
        if whole is None:
            whole = (t, env)
    if whole is None:
        return np.nan, np.nan, 0.0
    p, cov = np.polyfit(whole[0], np.log(whole[1]), 1, cov=True)
    return float(p[0]), float(np.sqrt(cov[0, 0])), 0.0


def centroid_amp(centroid: np.ndarray) -> float:
    return float(2 * np.std(centroid[-AMP_TURNS:]))


def tail_mean(x: np.ndarray) -> float:
    return float(np.mean(x[int((1 - TAIL) * len(x)):])) if len(x) else np.nan


def end_start(x: np.ndarray) -> float:
    return tail_mean(x) / x[0] if len(x) else np.nan


def nominal_frac(s: dict, plane: str) -> float:
    q = s[f"Q{plane}"]
    return round(q - np.fix(q), 5)


def _line(s: dict, plane: str, guess: float, search_Qs: float = SEARCH_QS) -> float:
    """Frequency [1/turn] of the strongest centroid line within +-search_Qs * Q_s of guess."""
    amp = s[f"c0_{plane}"]
    freq = np.fft.rfftfreq(s["nfft"])
    win = np.abs((freq - guess) / s["Qs"]) <= search_Qs
    return float(freq[win][np.argmax(amp[win])])


def betatron_line(ref: dict, plane: str) -> float:
    return _line(ref, plane, nominal_frac(ref, plane))


def _peaks(s: dict, plane: str, lo: float, hi: float) -> tuple[np.ndarray, np.ndarray]:
    """Local maxima of the centroid spectrum in [lo, hi] [1/turn]: (frequencies, amplitudes)."""
    amp = s[f"c0_{plane}"]
    freq = np.fft.rfftfreq(s["nfft"])
    k = np.flatnonzero((amp[1:-1] >= amp[:-2]) & (amp[1:-1] >= amp[2:])) + 1
    k = k[(freq[k] >= lo) & (freq[k] <= hi)]
    return freq[k], amp[k]


def follow_modes(runs: list[dict], plane: str, line: float, step_Qs: float = FOLLOW_QS) -> list[tuple]:
    """Mode 0 and mode -1 lines [1/turn] along runs ordered by the scan value, and whether they merged.

    The modes start at their unperturbed lines (line, line - Q_s). In each run the two strongest lines at
    least MERGE_BINS apart within +-step_Qs * Q_s of the previous positions are taken, the second only above
    twice the sidelobe envelope of the first at its distance, 2 A1 / (pi d) for d bins (the rectangular
    window of the unwindowed spectrum); each mode takes the one nearest its previous position.
    The modes have merged when only one such line is left; a merge stays merged. Returns [(mode 0, mode -1,
    merged)] per run.
    """
    out, merged = [], False
    f0, f1 = line, line - (runs[0]["Qs"] if runs else 0.0)
    for s in runs:
        w, b = step_Qs * s["Qs"], 1.0 / s["nfft"]
        if merged:
            f, a = _peaks(s, plane, f0 - w, f0 + w)
            f0 = f1 = float(f[np.argmax(a)]) if len(f) else f0
        else:
            f, a = _peaks(s, plane, min(f0, f1) - w, max(f0, f1) + w)
            order = np.argsort(a)[::-1]
            first, a1 = (f[order[0]], a[order[0]]) if len(f) else (f0, 0.0)
            second = next((f[i] for i in order[1:] if (d := abs(f[i] - first) / b) >= MERGE_BINS
                           and a[i] > 2 * a1 / (np.pi * d)), None)
            if second is None:
                merged, f0, f1 = True, float(first), float(first)
            elif abs(first - f0) + abs(second - f1) <= abs(first - f1) + abs(second - f0):
                f0, f1 = float(first), float(second)
            else:
                f0, f1 = float(second), float(first)
        out.append((f0, f1, merged))
    return out


def mode0_shift(f0: float, line: float, Qs: float) -> float:
    """Shift of the mode-0 line from the betatron line [Q_s]."""
    return (f0 - line) / Qs


def waterfall(runs: list[dict], plane: str, line: float, window: float = 3.0, points: int = 600):
    """log10 |head-tail spectrum| per run on a common (f - line)/Q_s grid: (grid, Z[grid, run])."""
    grid = np.linspace(-window, window, points)
    Z = np.full((points, len(runs)), np.nan)
    for i, s in enumerate(runs):
        f = np.fft.rfftfreq(s["nfft"])
        Z[:, i] = np.interp(grid, (f - line) / s["Qs"], np.log10(s[f"ht_{plane}"] + 1e-30))
    return grid, Z


def tail_ratio(x: np.ndarray, ref: np.ndarray) -> float:
    n = min(len(x), len(ref))
    return tail_mean(x[:n] / ref[:n]) if n else np.nan


def crossing(x, y, level):
    """First x where y reaches `level` coming from the side of y[0] (linear interpolation in log x); None if never."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if not len(y) or y[0] == level:
        return None
    side = np.sign(y[0] - level)
    for i in range(1, len(x)):
        if np.sign(y[i] - level) != side:
            t = (level - y[i - 1]) / (y[i] - y[i - 1])
            return float(np.exp(np.log(x[i - 1]) + t * (np.log(x[i]) - np.log(x[i - 1]))))
    return None
