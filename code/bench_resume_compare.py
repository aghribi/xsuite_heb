"""V23 step 1 benchmark reading (V23_PLAN.md): each case against its
reference (a), bit by bit over every dataset outside inputs/ and
metadata/; turn index; jobs, checkpoints and CPU models of the run.

Usage: python bench_resume_compare.py DIR
DIR holds cases.txt (lines "<case> <exp_id>", cases M_a, M_b, ... L_a,
...) and, per exp_id, output_combined.h5 and metadata.json copied from
the site.
"""
import json, sys
import h5py, numpy as np

root = sys.argv[1]
cases = dict(l.split() for l in open(f"{root}/cases.txt"))

def datasets(f):
    out = {}

    def add(n, d):   # visititems stops at the first non-None return
        if isinstance(d, h5py.Dataset) and not n.startswith(("inputs", "metadata")):
            out[n] = d[()]
    f.visititems(add)
    return out

for case, exp in cases.items():
    ref = cases[case[0] + "_a"]
    m = json.load(open(f"{root}/{exp}/metadata.json"))
    jobs = [j for j in m["job_history"] if j.get("action") in ("started", "resumed")]
    with h5py.File(f"{root}/{exp}/output_combined.h5", "r") as f, \
         h5py.File(f"{root}/{ref}/output_combined.h5", "r") as g:
        a, b = datasets(f), datasets(g)
        n = int(f.attrs["turns_written"])
        diff = sorted(set(a) ^ set(b)) + [k for k in sorted(set(a) & set(b))
               if a[k].shape != b[k].shape or a[k].tobytes() != b[k].tobytes()]
        index_ok = np.array_equal(f["turn"][()], np.arange(n))
    print(f"{case}: status {m['status']}, turns {n}, index 0..n-1 {index_ok}, jobs {len(jobs)},"
          f" checkpoints {len(m['checkpoints'])} ({sum(c['reason'] == 'timeout' for c in m['checkpoints'])} timeout),"
          f" CPUs {sorted({j.get('host_cpu_model') for j in jobs})}")
    print(f"   vs {case[0]}_a: {len(a)} datasets, " + ("IDENTICAL" if not diff else f"DIFFER {diff}"))
