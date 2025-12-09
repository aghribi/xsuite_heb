# Quick Reference Guide - FCC-ee HEB Xsuite Versions

## One-Line Summaries

| Version | One-Line Description |
|---------|---------------------|
| **v0** | Initial xsuite playground and exploration (2023-2024) |
| **v1** | Reference fork from Ali's collaborative work (Jul 2024) |
| **v2** | Core IBS+Wake+SR foundation with data management (Aug-Dec 2024) |
| **v3** | Portable self-contained tracking system (Sep 2024) |
| **v4** | IBS benchmark with LineSegmentMap from twiss (Sep 2024) |
| **v5** | Segmented IBS (n_segments innovation) (Sep 18, 2024) |
| **v6** | Full lattice tracking with modular collective effects (Nov 11, 2024) |
| **v7** | Equivalent LineSegmentMap research (Nov 19, 2024) |
| **v8** | Map vs Lattice benchmark + XWakes (Jan 2025) |
| **v9** | Linear map IBS validation (Jan-Feb 2025) |
| **v10** | XWakes vs PyHEADTAIL wakefield comparison (Feb 4, 2025) |
| **v11** | Code refactoring and IBS-wake interplay (Mar 25, 2025) |
| **v12** | Embedded diagnostic test framework (Apr 10, 2025) |
| **v13** | Space charge at 20 GeV injection (Mar-May 2025) |
| **v14** | Production base with full physics suite (Mar 25, 2025+) |
| **v15** | Production lattice tracking - systematic studies (May 7, 2025) |
| **v16** | Production map tracking - optimized efficiency (May 7, 2025) |

---

## "Which Version Should I Use?" Flowchart

```
START: What do you need?
│
├─ Learning xsuite basics? ──> v0
│
├─ Understanding the codebase?
│  ├─ Core concepts ──> v2
│  ├─ Clean code reference ──> v11
│  └─ Testing examples ──> v12
│
├─ Running production simulations?
│  ├─ Need maximum accuracy? ──> v15 (full lattice)
│  ├─ Need speed/efficiency? ──> v16 (map-based)
│  └─ Space charge studies? ──> v13
│
├─ Benchmarking/Validation?
│  ├─ IBS only ──> v4, v5, v9
│  ├─ Wakefields ──> v10
│  ├─ Map vs Lattice ──> v8
│  └─ Combined effects ──> v11, v14
│
├─ Developing new features?
│  ├─ Start from clean base ──> v11
│  └─ Need test framework ──> v12
│
└─ Portable deployment? ──> v3
```

---

## Feature Matrix

| Feature | v2 | v4 | v5 | v6 | v8 | v9 | v10 | v11 | v13 | v14 | v15 | v16 |
|---------|----|----|----|----|----|----|-----|-----|-----|-----|-----|-----|
| **Synchrotron Radiation** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| **IBS** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Wakefields** | ✓ | - | - | ✓ | ✓ | - | ✓ | ✓ | - | ✓ | ✓ | ✓ |
| **XWakes** | - | - | - | - | ✓ | - | ✓ | ✓ | - | ✓ | ✓ | ✓ |
| **Space Charge** | - | - | - | - | - | - | - | - | ✓ | - | - | - |
| **Chromaticity** | - | - | - | - | - | - | - | - | - | ✓ | ✓ | ✓ |
| **Amplitude Detuning** | - | - | - | - | - | - | - | - | - | ✓ | ✓ | ✓ |
| **Jitter** | - | - | - | - | - | - | - | - | - | ✓ | ✓ | ✓ |
| **Transverse Damper** | - | - | - | - | - | - | - | - | - | ✓ | ✓ | ✓ |
| **LineSegmentMap** | - | ✓ | ✓ | - | ✓ | ✓ | - | - | - | - | - | ✓ |
| **Full Lattice** | - | - | - | ✓ | ✓ | - | - | - | - | ✓ | ✓ | - |
| **Segmented IBS** | - | - | ✓ | - | - | ✓ | - | - | - | - | - | - |

---

## Common Tasks - Quick Lookup

### I want to understand...

**How IBS works in the code**
- Basic: [v4/README.md](../code/v4/README.md)
- Advanced: [v5/README.md](../code/v5/README.md)
- With full lattice: [v6/README.md](../code/v6/README.md)

**How wakefields are implemented**
- Basic: [v2/README.md](../code/v2/README.md)
- XWakes: [v8/README.md](../code/v8/README.md)
- Validation: [v10/README.md](../code/v10/README.md)

**How to use LineSegmentMap**
- Introduction: [v4/README.md](../code/v4/README.md)
- Optimization: [v7/README.md](../code/v7/README.md)
- Validation: [v9/README.md](../code/v9/README.md)

**Class structure and architecture**
- Early structure: [v2/README.md](../code/v2/README.md)
- Modular design: [v6/README.md](../code/v6/README.md)
- Clean reference: [v11/README.md](../code/v11/README.md)

### I need to...

**Run a quick IBS benchmark**
→ Use [v4](../code/v4/) - Stripped down, IBS-focused

**Compare different tracking methods**
→ Use [v8](../code/v8/) - Map vs Lattice comparison scripts

**Validate wakefield implementation**
→ Use [v10](../code/v10/) - XWakes vs PyHEADTAIL benchmarks

**Run production simulations with all effects**
→ Full accuracy: [v15](../code/v15/)
→ Fast execution: [v16](../code/v16/)

**Study space charge effects**
→ Use [v13](../code/v13/) - Space charge at injection

**Set up portable simulations for cluster**
→ Use [v3](../code/v3/) - Self-contained structure

**Create diagnostic tests**
→ Use [v12](../code/v12/) - Embedded test framework

---

## Code Quality & Documentation

| Version | Code Quality | Documentation | Recommended for Reference |
|---------|-------------|---------------|--------------------------|
| v0 | Exploratory | Basic | No - Early exploration |
| v1 | Reference | Moderate | Archive only |
| v2 | Foundation | Good | ✓ Core concepts |
| v3 | Portable | Good | Deployment structure |
| v4 | Focused | Good | ✓ IBS reference |
| v5 | Innovative | Good | ✓ Segmented IBS |
| v6 | Modular | Good | ✓ Full lattice |
| v7 | Research | Moderate | Map studies |
| v8 | Comparative | Good | ✓ Benchmarking |
| v9 | Validation | Good | Map validation |
| v10 | Benchmark | Excellent | ✓ Wake validation |
| v11 | **Clean** | **Excellent** | ✓✓ **Best code reference** |
| v12 | Testing | Good | ✓ Test framework |
| v13 | Specialized | Good | Space charge |
| v14 | Production | Excellent | ✓ Full physics |
| v15 | Production | Excellent | ✓✓ **Lattice production** |
| v16 | Production | Excellent | ✓✓ **Map production** |

---

## Performance Comparison

| Approach | Versions | Relative Speed | Accuracy | Use Case |
|----------|----------|----------------|----------|----------|
| **Full Lattice** | v6, v8, v15 | 1x (baseline) | Highest | Validation, detailed studies |
| **LineSegmentMap** | v4, v16 | ~10-100x faster | Very good (validated) | Production scans, parameter studies |
| **Segmented Map** | v5, v9 | ~5-50x faster | Excellent | Improved IBS approximation |

*Note: Actual speedup depends on lattice complexity, number of particles, and enabled physics*

---

## Physics Combinations Available

### v14, v15, v16 Production Versions

These versions support flexible combinations:

```
SR (Synchrotron Radiation)           - Always on
IBS (Intrabeam Scattering)          - Optional
Wake (Wakefields via XWakes)        - Optional
Chromaticity                        - Optional
Amplitude Detuning                  - Optional
Jitter                              - Optional
Transverse Damper                   - Optional
```

**Common configurations:**
- `0000`: SR only (baseline)
- `1000`: SR + Wake
- `1100`: SR + Wake + IBS
- `1110`: SR + Wake + IBS + Damper
- `1111`: All effects

See version-specific shell scripts (e.g., `single_track_xsuite1100.sh`) for examples.

---

## Directory Structure Evolution

**Early versions (v0-v5)**: Mixed structure
```
vX/
├── scripts.py
├── notebooks.ipynb
├── data/
└── outputs/
```

**Modern versions (v9+)**: Standardized structure
```
vX/
├── README.md
├── _classes/          # Python modules
├── _inputs/           # Parameters
├── _outputs/          # Results
├── _log/              # Logs
├── single_track*.py   # Main scripts
├── *.sh               # Job scripts
└── analysis.ipynb     # Analysis
```

---

## Shell Script Naming Convention (v14-v16)

Pattern: `single_track_xsuite[ABCD].sh`

Where each digit represents:
- A: Wake (0=off, 1=on)
- B: IBS (0=off, 1=on)
- C: Damper (0=off, 1=on)
- D: Other effects (0=off, 1=on)

**Examples:**
- `single_track_xsuite0000.sh`: SR only
- `single_track_xsuite1000.sh`: SR + Wake
- `single_track_xsuite1100.sh`: SR + Wake + IBS
- `single_track_xsuite1110.sh`: SR + Wake + IBS + Damper

---

## Key Innovations by Version

- **v2**: First complete implementation with data management
- **v5**: Segmented IBS kicks (n_segments)
- **v6**: Modular collective effects architecture
- **v8**: XWakes integration
- **v10**: Comprehensive wakefield validation
- **v11**: Clean, refactored codebase
- **v13**: Space charge implementation
- **v14**: Complete physics suite (chromaticity, detuning, jitter, damper)
- **v15/v16**: Production-ready with systematic physics combinations

---

## Collaboration & External References

- **v1**: Based on Ali's work
- **v13**: Inputs from Antoine Chance (space charge)
- **v10**: PyHEADTAIL comparison

---

## Last Updated
December 9, 2025

---

**Need more details?** See [README.md](README.md) for comprehensive documentation.
