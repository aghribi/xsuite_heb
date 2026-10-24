"""Single-bunch metrics of xsuite_heb runs, shared by summarise.py, views.py and the notebooks.

Per run, on the HDF5 data (runio.load_run), computed once by summarise.py and stored in the run summary:
  centroid_spectrum  |FFT| of the order-0 head-tail moment (centroid) on a 5-smooth length
  headtail_spectrum  amplitude-preserving head-tail spectrum, sum over moment orders
  growth_rate        exponential growth of a centroid envelope [1/turn], fit over the second half of the run
  centroid_amp       2 sigma of the centroid over the last 5000 turns [m]
  end_start          emittance at the end (last 20 % of turns) over its first-turn value
Per scan, on run summaries (summarise.summary / read_summary):
  betatron_line   true betatron line, measured on the lowest-intensity run in a +-4 Q_s window around the
                  nominal tune (moments/Q_x, Q_y are input values, offset from the tracked tune). The window
                  matters: <x> also carries a line at Q_s (dispersion at the monitor) that a global FFT
                  maximum picks up (R-0004).
  mode0_shift     shift of the dominant order-0 line from the betatron line, in Q_s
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


def growth_rate(envelope_source: np.ndarray, block: int = 100) -> float:
    """Growth rate [1/turn] of the block maximum of |u|, linear fit of its log over the second half."""
    amp = np.abs(envelope_source)
    nb = len(amp) // block
    if nb < 6:
        return np.nan
    env = amp[: nb * block].reshape(nb, block).max(axis=1)
    t = (np.arange(nb) + 0.5) * block
    sel = slice(nb // 2, nb)
    return float(np.polyfit(t[sel], np.log(np.maximum(env[sel], 1e-30)), 1)[0])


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


def mode0_shift(s: dict, plane: str, line: float) -> float:
    return (_line(s, plane, line) - line) / s["Qs"]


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
