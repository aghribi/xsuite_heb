"""
Build the V26.1 Z cycle files on the V26.1 turn period (KNOWN_ISSUES.md, issue 3).

The simulation gives time_ramp_s, energy_ramp_eV (total energy) and voltage_ramp_V to xtrack
(utilities62._set_ramp). xtrack maps turn n to the time t with n = integral of beta c dt / C, C the tracked line
length. Each output samples its source programme at the times of turns 0, 1, ... of the ring of circumference C
(Booster_parameter_table.json, Z mode), so that turn n of the simulation reads entry n of the file.

Outputs (_inputs/):
  cycle_Z_v261.pickle
      Upstream design: acc-models/fcc/fcc-ee-heb, branch Energy_ramps, energy_ramps/results_Zmode_V26_1_inner_side.pickle
      (provenance.json), filling programme. Plateau, ramp to 45.6 GeV without overshoot, flat top. Ends at extraction
      (last turn at the top energy); the source then returns to the injection energy.
      phi_s converted from the RF crest to the convention of the other cycle files: pi/2 + phi_s(source).
  cycle_Z_overshoot_no_wigglers_v261c.pickle
      Overshoot design: cycle_Z_overshoot_no_wigglers_v261.pickle (PA31 energy programme, voltage from
      remap_voltage_ramp.py), resampled. Its source turn period corresponds to the PA31 circumference.
Both keep the source energy unchanged (total energy; both sources start at 20.000 GeV). The turn times take
gamma = 1 + E / m (kinetic reading, as when the files were made): 1e-14 of a turn from E / m.
  cycle_Z_v261_hold4s.pickle, cycle_Z_overshoot_no_wigglers_v261c_hold4s.pickle
      The two cycles above with the flat top held for HOLD_S at the last energy and voltage. phi_s is not read by the
      simulation and is kept at its last value.

Usage (from code/):
    uv run python _inputs/make_cycle_v261.py                 # write both files
    uv run python _inputs/make_cycle_v261.py --plot DIR      # also one figure per file in DIR
"""
import argparse
import hashlib
import json
import pickle
from pathlib import Path

import numpy as np
from scipy.constants import c, physical_constants

HERE = Path(__file__).resolve().parent
ELECTRON_MASS_EV = physical_constants["electron mass energy equivalent in MeV"][0] * 1e6
UPSTREAM = "_inputs/cycles_upstream/results_Zmode_V26_1_inner_side.pickle"
OVERSHOOT = "_inputs/cycle_Z_overshoot_no_wigglers_v261.pickle"
HOLD_S = 4.0   # about 5 horizontal damping times at 45.6 GeV (Booster_parameter_table.json)


def turn_times(t_src, e_src, circumference, t_end):
    """Times of turns 0, 1, ... up to t_end: each turn lasts circumference / (beta c) at the energy of its start."""
    times = [0.0]
    while True:
        g = 1 + np.interp(times[-1], t_src, e_src) / ELECTRON_MASS_EV
        nxt = times[-1] + circumference / (np.sqrt(1 - 1 / g ** 2) * c)
        if nxt > t_end:
            return np.array(times)
        times.append(nxt)


def resample(t_src, arrays, circumference, t_end, meta):
    t = turn_times(t_src, arrays["energy_ramp_eV"], circumference, t_end)
    turn = {"turn_ramp": np.arange(len(t)), "time_ramp_s": t}
    turn.update({k: np.interp(t, t_src, v) for k, v in arrays.items()})
    return {"turn": turn, "meta": {**meta, "circumference_m": circumference, "n_turns": len(t),
                                   "made_by": "_inputs/make_cycle_v261.py"}}


def hold(cyc, seconds, circumference):
    """Copy of a cycle with its last energy and voltage held for seconds."""
    t = cyc["turn"]
    g = 1 + t["energy_ramp_eV"][-1] / ELECTRON_MASS_EV
    dt = circumference / (np.sqrt(1 - 1 / g ** 2) * c)
    n = int(round(seconds / dt))
    turn = {k: np.r_[v, np.full(n, v[-1])] for k, v in t.items()}
    turn["turn_ramp"] = np.arange(len(t["turn_ramp"]) + n)
    turn["time_ramp_s"] = np.r_[t["time_ramp_s"], t["time_ramp_s"][-1] + dt * np.arange(1, n + 1)]
    meta = cyc["meta"]
    return {"turn": turn, "meta": {**meta, "design": f"{meta['design']}, flat top held {seconds:g} s", "hold_s": seconds,
                                   "n_turns": len(turn["turn_ramp"])}}


def sha256(path):
    return hashlib.sha256((HERE.parent / path).read_bytes()).hexdigest()


def build():
    circumference = float(json.loads((HERE / "Booster_parameter_table.json").read_text())["z"]["CIRCUMFERENCE"])
    prov = json.loads((HERE / "provenance.json").read_text())["cycle/results_Zmode_V26_1_inner_side.pickle"]
    if sha256(UPSTREAM) != prov["sha256"]:
        raise SystemExit(f"{UPSTREAM}: sha256 differs from provenance.json")
    # the repo's own inputs (provenance.json and this repo's history), same format the simulation reads
    up = pickle.loads((HERE.parent / UPSTREAM).read_bytes())
    ov = pickle.loads((HERE.parent / OVERSHOOT).read_bytes())["turn"]

    e = np.asarray(up["energy_ramp_filling"], float)
    t_up = np.asarray(up["time_ramp_filling"], float)
    i_ext = int(np.flatnonzero(e == e.max())[-1])   # last sample at the top energy: extraction
    new = resample(t_up, {"energy_ramp_eV": e, "voltage_ramp_V": np.asarray(up["total_RF_voltage_filling"], float),
                          "phi_s": np.pi / 2 + np.asarray(up["phi_s_filling"], float)},
                   circumference, t_up[i_ext],
                   {"design": "upstream V26.1 inner side, no overshoot, ends at extraction",
                    "source": prov["repo"], "branch": prov["branch"], "commit": prov["commit"],
                    "source_file": prov["remote_path"], "source_sha256": prov["sha256"], "programme": "filling",
                    "phi_s": "pi/2 + source phi_s (source measured from the RF crest)"})

    t_ov = np.asarray(ov["time_ramp_s"], float)
    keys = ["energy_ramp_eV", "voltage_ramp_V", "phi_s", "magnetic_field_T"]
    over = resample(t_ov, {k: np.asarray(ov[k], float) for k in keys}, circumference, t_ov[-1],
                    {"design": "overshoot, PA31 energy programme, V26.1 voltage (remap_voltage_ramp.py)",
                     "source_file": OVERSHOOT, "source_sha256": sha256(OVERSHOOT)})
    return {"_inputs/cycle_Z_v261.pickle": new, "_inputs/cycle_Z_overshoot_no_wigglers_v261c.pickle": over,
            "_inputs/cycle_Z_v261_hold4s.pickle": hold(new, HOLD_S, circumference),
            "_inputs/cycle_Z_overshoot_no_wigglers_v261c_hold4s.pickle": hold(over, HOLD_S, circumference)}


def plot(path, cyc, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = cyc["turn"]
    n, time = t["turn_ramp"], t["time_ramp_s"]
    fig, (ax, axp) = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True, height_ratios=[3, 1.4])
    ax.plot(n, t["energy_ramp_eV"] / 1e9, color="C0")
    ax.set_ylabel("E [GeV]", color="C0")
    axv = ax.twinx()
    axv.plot(n, t["voltage_ramp_V"] / 1e6, color="C3")
    axv.set_ylabel("V_RF [MV]", color="C3")
    top = ax.secondary_xaxis("top", functions=(lambda x: np.interp(x, n, time), lambda s: np.interp(s, time, n)))
    top.set_xlabel("time [s]")
    axp.plot(n, t["phi_s"], color="C2")
    axp.set_ylabel("φs [rad]")
    axp.set_xlabel("turn")
    ax.set_xlim(0, n[-1])
    m = cyc["meta"]
    ax.set_title(f"{Path(path).name}: {m['design']}\nC = {m['circumference_m']:.3f} m, {m['n_turns']} turns", fontsize=9)
    fig.tight_layout()
    out = Path(out_dir) / f"{Path(path).stem}.png"
    fig.savefig(out, dpi=130)
    print(f"wrote {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plot", metavar="DIR", help="also write one figure per file in DIR")
    a = ap.parse_args()
    for path, cyc in build().items():
        (HERE.parent / path).write_bytes(pickle.dumps(cyc))
        tt = cyc["turn"]
        print(f"wrote {path}: {cyc['meta']['n_turns']} turns, {tt['time_ramp_s'][-1]:.4f} s, "
              f"E {tt['energy_ramp_eV'][0] / 1e9:.3f} to {tt['energy_ramp_eV'].max() / 1e9:.3f} GeV, sha256 {sha256(path)[:12]}")
        if a.plot:
            plot(path, cyc, a.plot)


if __name__ == "__main__":
    main()
