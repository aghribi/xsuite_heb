#!/usr/bin/env python3
"""
v22 RF-frequency campaign analysis (run on CC-IN2P3, where the HDF5 files live).

    python _analysis/v22_rf_campaign.py [--results <site results root>] [--out _analysis/v22_campaign]

Discovers the v22 runs by exp_id (tag _f800/_f650/_f600) and writes
  <out>/summary.json          per-run metrics + per-frequency thresholds
  <out>/mw_sigma_delta.pdf    microwave: sigma_delta(N) / sigma_delta(N_ref) vs turn and vs N
  <out>/tmci_growth.pdf       TMCI: centroid growth rate and mode-0 tune shift vs N

Microwave metric. At 20 GeV the linac sigma_delta (1e-3) is far above the SR equilibrium and
tau_L ~ 15 000 turns, so sigma_delta decays even at zero intensity. Each run is therefore compared
turn by turn with the lowest-intensity run at the same frequency (wake negligible):
    r_delta(N) = <sigma_delta(N) / sigma_delta(N_ref)> over the last 20 % of turns.
The microwave threshold is the N at which r_delta crosses the level of studies/v22_microwave_scan.yaml (linear interpolation).
sigma_z is reported the same way: it grows below threshold too (potential-well lengthening).

TMCI metric. Exponential growth rate of the centroid envelope (max(|mean_x|, |mean_y|) per
100-turn block, fit of log-amplitude over the second half of the run), and the coherent tune
of the centroid (FFT peak, Hann window) relative to the lowest-intensity run, in units of Qs.
The TMCI threshold is the N at which the growth rate crosses the level of studies/v22_tmci_scan.yaml; noise-driven runs
below threshold sit at ~0.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

import numpy as np
import yaml

os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")
import h5py  # noqa: E402

ID_RE = re.compile(r"^(?P<scen>\w{4})_w(?P<w>\d)_i(?P<i>\d)_d(?P<d>\d)_sc(?P<sc>\d)_c(?P<c>\d)_j\d\d"
                   r"_f(?P<f>\d+)_n(?P<n>[0-9p]+)_(?P<origin>map|lattice)_(?P<mode>\w)_(?P<ts>\d{8}_\d{6})$")
_STUDIES = Path(__file__).resolve().parent / "studies"
MW_THRESHOLD = yaml.safe_load((_STUDIES / "v22_microwave_scan.yaml").read_text())["thresholds"]["sigma_e_ratio"]
TMCI_RATE_THRESHOLD = yaml.safe_load((_STUDIES / "v22_tmci_scan.yaml").read_text())["thresholds"]["growth_rate"]


def _get(group, *names):
    for n in names:
        if n in group:
            return np.asarray(group[n][()])
    return None


def load_run(path: Path, since: str | None = None) -> dict | None:
    m = ID_RE.match(path.name)
    if not m or (since and m["ts"] < since):
        return None
    h5 = path / "data" / "output_combined.h5"
    if not h5.exists():
        live = path / "data" / "output_live.h5"
        h5 = live if live.exists() else h5
    if not h5.exists():
        return None
    try:
        with h5py.File(h5, "r") as f:
            b = f["bunch"]
            run = dict(
                exp_id=path.name, f_MHz=int(m["f"]), N=float(m["n"].replace("p", ".")) * 1e10,
                wake=int(m["w"]), ibs=int(m["i"]), damper=int(m["d"]), chroma=int(m["c"]),
                sigma_e=_get(b, "sigma_e", "sigma_delta"), sigma_z=_get(b, "sigma_z"),
                mean_x=_get(b, "mean_x"), mean_y=_get(b, "mean_y"),
                Qs=float(f["moments"]["Q_s"][()]) if "moments" in f and "Q_s" in f["moments"] else None,
                moments="moments" in f and "mom_x" in f["moments"],
            )
    except (OSError, RuntimeError, KeyError) as e:
        print(f"  skip {path.name}: {e}")
        return None
    n = np.count_nonzero(np.isfinite(run["sigma_z"]) & (run["sigma_z"] > 0)) if run["sigma_z"] is not None else 0
    run["turns"] = int(n)
    for k in ("sigma_e", "sigma_z", "mean_x", "mean_y"):
        if run[k] is not None:
            run[k] = run[k][:n]
    return run


def crossing(x, y, level):
    """First x where y crosses `level` upwards (linear interpolation in log x); None if never."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    for i in range(1, len(x)):
        if y[i - 1] < level <= y[i]:
            t = (level - y[i - 1]) / (y[i] - y[i - 1])
            return float(np.exp(np.log(x[i - 1]) + t * (np.log(x[i]) - np.log(x[i - 1]))))
    return None


def growth_rate(mx, my, block=100):
    amp = np.maximum(np.abs(mx), np.abs(my))
    nb = len(amp) // block
    if nb < 6:
        return np.nan
    env = amp[: nb * block].reshape(nb, block).max(axis=1)
    t = (np.arange(nb) + 0.5) * block
    sel = slice(nb // 2, nb)
    y = np.log(np.maximum(env[sel], 1e-30))
    return float(np.polyfit(t[sel], y, 1)[0])


def centroid_tune(u):
    u = np.asarray(u, float) - np.mean(u)
    if len(u) < 256:
        return np.nan
    spec = np.abs(np.fft.rfft(u * np.hanning(len(u))))
    k = int(np.argmax(spec[1:])) + 1
    if 1 <= k < len(spec) - 1:   # parabolic interpolation of the peak
        a, b, c = np.log(spec[k - 1:k + 2] + 1e-300)
        k = k + 0.5 * (a - c) / (a - 2 * b + c)
    return k / len(u)


def analyse(results: Path, out: Path, since: str | None = None):
    runs = [r for p in sorted(results.iterdir()) if p.is_dir() and (r := load_run(p, since))]
    print(f"{len(runs)} v22 runs found in {results}")
    summary = {"runs": [], "microwave": {}, "tmci": {}}

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {800: "#66748e", 650: "#107895", 600: "#e64173"}

    # ── microwave: moments off, chroma 1 ──
    mw = [r for r in runs if not r["moments"] and r["chroma"] == 1 and r["wake"] and r["turns"] > 500]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    for f in sorted({r["f_MHz"] for r in mw}, reverse=True):
        rs = sorted([r for r in mw if r["f_MHz"] == f], key=lambda r: r["N"])
        ref = rs[0]
        Ns, rd, rz = [], [], []
        for r in rs:
            n = min(r["turns"], ref["turns"])
            ratio_d = r["sigma_e"][:n] / ref["sigma_e"][:n]
            ratio_z = r["sigma_z"][:n] / ref["sigma_z"][:n]
            tail = slice(int(0.8 * n), n)
            Ns.append(r["N"]); rd.append(float(np.mean(ratio_d[tail]))); rz.append(float(np.mean(ratio_z[tail])))
            if r is not ref:
                axes[0].plot(ratio_d, color=colors.get(f), alpha=0.35 + 0.65 * r["N"] / rs[-1]["N"], lw=1)
        axes[1].plot(Ns, rd, "o-", color=colors.get(f), label=f"{f} MHz")
        axes[2].plot(Ns, rz, "o-", color=colors.get(f), label=f"{f} MHz")
        summary["microwave"][f] = dict(N=Ns, r_delta=rd, r_z=rz, N_ref=ref["N"],
                                       threshold_N=crossing(Ns, rd, MW_THRESHOLD))
    axes[0].set(xlabel="turn", ylabel=r"$\sigma_\delta(N)/\sigma_\delta(N_\mathrm{ref})$", title="microwave: energy spread vs turn")
    axes[1].axhline(MW_THRESHOLD, color="k", lw=0.8, ls="--")
    axes[1].set(xscale="log", xlabel="N", ylabel=r"$\sigma_\delta$ ratio (last 20%)", title="energy-spread growth")
    axes[2].set(xscale="log", xlabel="N", ylabel=r"$\sigma_z$ ratio (last 20%)", title="bunch lengthening")
    for ax in axes[1:]:
        ax.axvline(2.5e10, color="0.6", lw=0.8); ax.legend(fontsize=9)
    fig.tight_layout(); fig.savefig(out / "mw_sigma_delta.pdf"); plt.close(fig)

    # ── TMCI: moments on, chroma 0 ──
    tm = [r for r in runs if r["moments"] and r["chroma"] == 0 and r["wake"] and r["turns"] > 1000]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for f in sorted({r["f_MHz"] for r in tm}, reverse=True):
        rs = sorted([r for r in tm if r["f_MHz"] == f], key=lambda r: r["N"])
        rates = [growth_rate(r["mean_x"], r["mean_y"]) for r in rs]
        q0x = centroid_tune(rs[0]["mean_x"]); q0y = centroid_tune(rs[0]["mean_y"])
        dqx = [(centroid_tune(r["mean_x"]) - q0x) / r["Qs"] if r["Qs"] else np.nan for r in rs]
        dqy = [(centroid_tune(r["mean_y"]) - q0y) / r["Qs"] if r["Qs"] else np.nan for r in rs]
        Ns = [r["N"] for r in rs]
        axes[0].plot(Ns, rates, "o-", color=colors.get(f), label=f"{f} MHz")
        axes[1].plot(Ns, dqx, "o-", color=colors.get(f), label=f"{f} MHz, x")
        axes[1].plot(Ns, dqy, "s--", color=colors.get(f), label=f"{f} MHz, y")
        summary["tmci"][f] = dict(N=Ns, growth_rate=rates, dQx_over_Qs=dqx, dQy_over_Qs=dqy,
                                  turns=[r["turns"] for r in rs], Qs=rs[0]["Qs"],
                                  threshold_N=crossing(Ns, rates, TMCI_RATE_THRESHOLD))
    axes[0].axhline(TMCI_RATE_THRESHOLD, color="k", lw=0.8, ls="--")
    axes[0].set(xscale="log", xlabel="N", ylabel="centroid growth rate [1/turn]", title="TMCI: growth rate")
    axes[1].set(xscale="log", xlabel="N", ylabel=r"$\Delta Q_\mathrm{coh}/Q_s$ (centroid)", title="mode-0 coherent shift")
    for ax in axes:
        ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out / "tmci_growth.pdf"); plt.close(fig)

    for r in runs:
        summary["runs"].append({k: r[k] for k in ("exp_id", "f_MHz", "N", "wake", "ibs", "damper", "chroma",
                                                  "moments", "turns", "Qs")})
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=lambda o: None))
    print(json.dumps({"microwave": {f: v["threshold_N"] for f, v in summary["microwave"].items()},
                      "tmci": {f: v["threshold_N"] for f, v in summary["tmci"].items()}}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.environ.get("XSH_RESULTS"), required=not os.environ.get("XSH_RESULTS"),
                    help="results root of the site (default $XSH_RESULTS from sites/<site>.env)")
    ap.add_argument("--out", default="_analysis/v22_campaign")
    ap.add_argument("--since", default="20261015_114200",
                    help="ignore runs with an exp_id timestamp before this (YYYYmmdd_HHMMSS); "
                         "default skips the 2026-10-15 11:18 submission hit by the wake temp-file race")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    analyse(Path(a.results), out, a.since)
