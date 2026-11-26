#!/usr/bin/env python3
"""
B8a (V23_PLAN.md step 8): the analysis metrics on synthetic signals with a known answer.

    uv run --with numpy --with pandas --with pyyaml --with matplotlib --with h5py --with scipy \
        python tests/analysis/synthetic.py

growth   logistic envelope over a noise floor, g 1e-4, 1e-3, 1e-2 /turn, saturation at 20, 50, 100 % of
         15000 turns, 3 noise seeds; pass |g_fit / g - 1| < 5 % where the envelope spans a factor 100
         (others listed, out of domain); noise only: g within 3 standard errors of 0
modes    mode 0 moving from 0 to -1.2 Q_s, mode -1 from -1 Q_s towards it, merging; amplitude ratio
         mode -1 / mode 0 of 0.1, 1, 10; pure lines, and broad noise-driven lines (each mode a sum of
         2000 oscillators, random phases, Gaussian tune spread 0.03 Q_s, 3 seeds); pass: mode-0 shift
         within one Welch bin until the merge (the declared one when earlier), merge (no second line,
         metrics.follow_modes) found no later than one scan step after the true one; the true separation at
         the declared merge is listed (resolution)
welch    relative standard deviation of the Welch spectrum of white noise (200 realisations) within 10 %
         of metrics.welch_spectrum's r
ratios   sigma_delta tails of 3 wake-off seeds and a scan with a known onset; pass: onset within one step
Exit code 1 on any failure.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "code" / "_analysis"))
import metrics as mt  # noqa: E402
from views import _excess  # noqa: E402

TURNS = 15000
failures = []


def report(name, ok, detail):
    print(f"  {'PASS' if ok else 'FAIL'}  {name:44s} {detail}")
    if not ok:
        failures.append(name)


def logistic(g, f_sat, seed, floor=1e-6, a_sat=1e-2, q=0.225):
    """Centroid with a logistic envelope at a_sat / 2 at turn f_sat * TURNS, over Gaussian noise."""
    t = np.arange(TURNS)
    a0 = a_sat / (1 + np.exp(g * f_sat * TURNS))
    amp = a_sat / (1 + (a_sat / a0 - 1) * np.exp(-g * t))
    return amp * np.cos(2 * np.pi * q * t) + floor * np.random.default_rng(seed).standard_normal(TURNS)


def growth():
    print("growth")
    for g in (1e-4, 1e-3, 1e-2):
        for f in (0.2, 0.5, 1.0):
            errs, out = [], False
            for seed in range(3):
                u = logistic(g, f, seed)
                env = np.abs(u).reshape(-1, 100).max(axis=1)
                if env.max() / env[:3].mean() < 100:
                    out = True
                    continue
                rate, _, phase = mt.growth_rate(u)
                errs.append(rate / g - 1 if phase else np.inf)
            name = f"g {g:.0e}, saturation at {f:.0%}"
            if out and not errs:
                print(f"  OUT   {name:44s} spans less than a factor 100")
                continue
            e = np.max(np.abs(errs))
            report(name, e < 0.05, f"max |g_fit / g - 1| {e:.3f}")
    for seed in range(3):
        u = 1e-6 * np.random.default_rng(seed).standard_normal(TURNS)
        rate, err, phase = mt.growth_rate(u)
        report(f"noise only, seed {seed}", abs(rate) < 3 * err and not phase,
               f"g {rate:.2e} +- {err:.1e}, phase {phase:.0f}")


def broad(f, spread, rng, m=2000):
    """Centroid of m oscillators with random phases and a Gaussian tune spread about f."""
    t = np.arange(TURNS)
    q = f + spread * rng.standard_normal(m)
    ph = rng.uniform(0, 2 * np.pi, m)
    return sum(np.cos(2 * np.pi * np.outer(t, q[i:i + 500]) + ph[i:i + 500]).sum(1)
               for i in range(0, m, 500)) / np.sqrt(m / 2)


def modes():
    print("modes")
    qs, line, steps = 0.02, 0.225, 15
    bin_qs = 1.0 / mt.WELCH_TURNS / qs
    x = np.linspace(0, 1, steps)
    x_merge = 1 / 1.4   # -1.2 x = -1 + 0.2 x
    k_true = int(np.argmax(x >= x_merge - 1e-12))   # linspace puts x_10 on x_merge to the last digit
    t = np.arange(TURNS)
    for kind, seeds in (("pure", [0]), ("broad", [0, 1, 2])):
        for ratio in (0.1, 1.0, 10.0):
            for seed in seeds:
                runs, true0 = [], []
                for k, xk in enumerate(x):
                    rng = np.random.default_rng(1000 * seed + k)
                    merged = xk >= x_merge
                    f0 = line + qs * (-1.2 * min(xk, x_merge))
                    f1 = line + qs * (-1 + 0.2 * xk)
                    if kind == "pure":
                        u = np.cos(2 * np.pi * f0 * t) + (0 if merged else ratio) * np.cos(2 * np.pi * f1 * t)
                    else:
                        u = broad(f0, 0.03 * qs, rng) + (0 if merged else ratio * broad(f1, 0.03 * qs, rng))
                    u += 1e-3 * rng.standard_normal(TURNS)
                    p, n, r = mt.welch_spectrum(u)
                    runs.append({"w0_x": p, "nwelch": n, "w0_err_x": r, "Qs": qs, "Qx": 0.0})
                    true0.append((f0 - line) / qs)
                got = mt.follow_modes(runs, "x", line, x)
                k_got = next((k for k, (_, _, m) in enumerate(got) if m), None)
                before = range(min(k_true, steps if k_got is None else k_got))
                err = max(abs(mt.mode0_shift(got[k][0], line, qs) - true0[k]) for k in before)
                name = f"{kind}, ratio {ratio:g}, seed {seed}"
                report(f"{name}: mode-0 shift before the merge", err <= bin_qs * (1 + 1e-9),
                       f"max error {err:.4f} Q_s, bin {bin_qs:.4f} Q_s")
                sep = "" if k_got is None else f", true separation there {1.4 * max(0, x_merge - x[k_got]):.3f} Q_s"
                report(f"{name}: merge step", k_got is not None and k_got <= k_true + 1,
                       f"found {k_got}, true {k_true}{sep}")


def welch_error():
    print("welch")
    rng = np.random.default_rng(0)
    ps = []
    for _ in range(200):
        p, _, r = mt.welch_spectrum(rng.standard_normal(TURNS))
        ps.append(p[1:-1])
    ps = np.array(ps)
    got = float(np.mean(ps.std(axis=0) / ps.mean(axis=0)))
    report("relative error of the Welch spectrum", abs(got / r - 1) < 0.1, f"measured {got:.4f}, r {r:.4f}")


def ratios():
    print("ratios")
    rng = np.random.default_rng(0)
    spread = 0.01
    n = np.geomspace(1e9, 1e11, 15)
    for onset in (5e9, 2e10):
        refs = list(1.0 + spread * rng.standard_normal(3))
        clean = 1.0 + 0.2 * np.maximum(0, np.log(n / onset))
        tails = clean + spread * rng.standard_normal(len(n))
        exc = np.array([_excess(v, refs) for v in tails])
        k_got = int(np.argmax(exc >= 3)) if (exc >= 3).any() else None
        ref_sd = np.std(refs, ddof=1) / np.mean(refs)
        k_true = int(np.argmax(clean / np.mean(refs) - 1 >= 3 * ref_sd))
        report(f"onset {onset:.0e}", k_got is not None and abs(k_got - k_true) <= 1,
               f"found step {k_got}, true {k_true}")


if __name__ == "__main__":
    growth()
    modes()
    welch_error()
    ratios()
    print(f"{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)
