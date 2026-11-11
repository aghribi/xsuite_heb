"""V23 step 1 benchmark (h): run_simulation.py with an exception on one rank.

Usage, from code/ (bench_resume.sh FAULT=rank:turn):
    mpirun -n 4 python bench_resume_fault.py RANK TURN [run_simulation args]

Raises RuntimeError on rank RANK in the statistics of the chunk ending at
TURN, and writes the time of the fault to $FAULT_STAMP. Pass: every rank
exits non-zero within 60 s of that time, the traceback is in the run's
logs/ folder.
"""
import os
import runpy
import sys
import time

import _classes.utilities62 as u

rank, turn = int(sys.argv[1]), int(sys.argv[2])
sys.argv = ["run_simulation.py", *sys.argv[3:]]
compute = u._collective_._compute_statistics


def faulty(self, mon, n_turns_chunk):
    """_compute_statistics, failing on rank RANK at TURN."""
    if self.rank == rank and int(mon.stop_at_turn) == turn:
        with open(os.environ["FAULT_STAMP"], "w") as f:
            f.write(f"{time.time():.1f}\n")
        raise RuntimeError(f"benchmark (h): fault on rank {rank} at turn {turn}")
    return compute(self, mon, n_turns_chunk)


u._collective_._compute_statistics = faulty
runpy.run_path("run_simulation.py", run_name="__main__")
