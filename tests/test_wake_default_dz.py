"""Default wake slice width from the table (KNOWN_ISSUES 42, B42f).

wake_table.default_dz: the smallest bunch length of the wake
potentials over M_SLICES, from the header key `wake_sigma_m` or the
sha256 of the file; an unknown table is refused.

    PYTHONPATH=code python tests/test_wake_default_dz.py
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from _classes import rf_scaling as rs
from _classes.wake_table import M_SLICES, default_dz, read_wake_table

INPUTS = Path(__file__).parent.parent / "code" / "_inputs"
SCALED = INPUTS / "wake_scaled"


def sigma_from_name(name):
    """Smallest bunch length [m] that the file name states."""
    for tag, sigma in (("_s0.6", 0.6e-3), ("_rw0.2", 0.2e-3),
                       ("_rw0.1", 0.1e-3)):
        if tag in name:
            return sigma
    return 0.4e-3


def main():
    """Run the four checks of B42f; exit 1 on a failure."""
    bad = []
    tables = [*sorted(SCALED.glob("*.csv")), INPUTS / "heb_wake_total.csv"]
    for path in tables:
        want = sigma_from_name(path.name) / M_SLICES
        if not np.isclose(default_dz(path), want, rtol=1e-12):
            bad.append(f"{path.name}: {default_dz(path)} against {want}")
    print(f"(i) {len(tables)} tables by sha256")
    budget = sorted((INPUTS / "wake_budget").glob("*.ecsv"))
    for path in budget:
        if not np.isclose(default_dz(path), 0.4e-3 / M_SLICES, rtol=1e-12):
            bad.append(f"{path.name}: {default_dz(path)}")
    print(f"(ii) {len(budget)} budget tables by header")
    with tempfile.TemporaryDirectory() as tmp:
        new = rs.total(rs.model(rw_sigma_mm=0.2, grid="rw")).write_ecsv(
            Path(tmp) / "new.csv", comment="RW term at 0.2 mm, test: a, b")
        if not np.isclose(default_dz(new), 0.2e-3 / M_SLICES, rtol=1e-12):
            bad.append(f"new table: {default_dz(new)}")
        ref = read_wake_table(SCALED / "heb_wake_rf800_ref_rw0.2_grw.csv")
        if not read_wake_table(new).equals(ref):
            bad.append("new table: columns differ from _rw0.2_grw")
        print(f"(iii) new table by header: {default_dz(new) * 1e6:.2f} um")
        data = bytearray(tables[0].read_bytes())
        data[-2] = ord("1") if data[-2] != ord("1") else ord("2")
        changed = Path(tmp) / "changed.csv"
        changed.write_bytes(data)
        try:
            default_dz(changed)
            bad.append("changed table accepted")
        except KeyError:
            print("(iv) changed table refused")
    for line in bad:
        print("FAIL", line)
    print("B42f", "FAIL" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
