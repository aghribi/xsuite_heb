"""env-check: compare the running environment with environment/fccee_sim.pip.txt; print the physics-relevant versions.

Run inside the image (tools/site.sh <site> envcheck). Exit 1 on any missing or different package.
"""
import pathlib
import sys
from importlib.metadata import PackageNotFoundError, version

root = pathlib.Path(__file__).resolve().parent.parent
bad = 0
for line in (root / "environment/fccee_sim.pip.txt").read_text().splitlines():
    if not line or line.startswith("#"):
        continue
    name, want = line.split("==")
    try:
        have = version(name)
    except PackageNotFoundError:
        have = "absent"
    if have != want:
        print(f"MISMATCH {name}: lock {want}, image {have}")
        bad += 1
print("python", sys.version.split()[0], "| prefix", sys.prefix)
print(" ".join(f"{p}={version(p)}" for p in ("xtrack", "xpart", "xfields", "xobjects", "xdeps", "xwakes", "numpy", "scipy", "mpi4py", "h5py")))
print("lock check:", "OK" if not bad else f"{bad} mismatches")
sys.exit(1 if bad else 0)
