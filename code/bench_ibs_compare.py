"""V23 step 3 benchmark reading (V23_PLAN.md): IBS on the map against
IBS on the lattice, 20 GeV, SR and IBS only.

Metric: emit_x and sigma_delta of each IBS run over the SR-only run of
the same origin and seed, turn by turn, mean over turns 7800 to 8000.
Pass: per N, lattice minus map (seed means) within 2 pooled seed std,
both observables.

Usage: python bench_ibs_compare.py DIR
DIR holds one folder per Slurm job id with output_combined.h5 copied
from the site.
"""
import glob
import sys
from collections import defaultdict

import h5py
import numpy as np

TURNS = slice(7800, 8000)
OBS = {"emit_x": "emit_x", "sigma_delta": "sigma_e"}


def read(path):
    with h5py.File(path, "r") as f:
        inp, meta = f["inputs"], f["metadata"]
        key = (inp["origin"][()].decode(), bool(inp["ibs"][()]),
               float(inp["Np"][()]), int(inp["seed"][()]))
        info = (meta["code_commit"][()].decode(),
                int(inp["n_macroparticles"][()]), len(f["turn"]))
        return key, info, {k: f["bunch"][v][()] for k, v in OBS.items()}


def main(root):
    runs, infos = {}, set()
    for p in sorted(glob.glob(f"{root}/*/output_combined.h5")):
        key, info, data = read(p)
        assert key not in runs, f"two runs for {key}"
        runs[key] = data
        infos.add(info)
    print("commit, macroparticles, turns:", sorted(infos))
    ratio = defaultdict(list)   # (origin, N, obs) -> per-seed values
    for (origin, ibs, n, seed), data in sorted(runs.items()):
        if not ibs:
            continue
        sr = next(d for (o, i, _, s), d in runs.items()
                  if o == origin and not i and s == seed)
        for obs in OBS:
            r = (data[obs] / sr[obs])[TURNS].mean()
            ratio[origin, n, obs].append(r)
    ok = True
    for n in sorted({k[1] for k in ratio}):
        for obs in OBS:
            lat = np.array(ratio["lattice", n, obs])
            mp = np.array(ratio["map", n, obs])
            assert len(lat) == len(mp) == 3, (n, obs)
            lim = 2 * np.sqrt((lat.var(ddof=1) + mp.var(ddof=1)) / 2)
            d = lat.mean() - mp.mean()
            ok &= abs(d) <= lim
            print(f"N {n:.2e} {obs:11s} lattice {lat.mean():.4f} "
                  f"+- {lat.std(ddof=1):.4f}, map {mp.mean():.4f} "
                  f"+- {mp.std(ddof=1):.4f}, lattice - map {d:+.4f} "
                  f"(limit {lim:.4f})")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main(sys.argv[1])
