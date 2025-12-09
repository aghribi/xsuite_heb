# FCC-ee HEB Xsuite Development - Version Summary

**Author:** Adnan Ghribi
**Project:** FCC-ee High Energy Booster - Single Bunch Instabilities & Collective Effects
**Last Updated:** December 9, 2025

---

## Quick Navigation

| Version | Date | Focus Area | Key Feature | Recommended For |
|---------|------|------------|-------------|-----------------|
| [v0](../code/v0/) | 2023-2024 | Exploration | Initial xsuite playground | Understanding xsuite basics |
| [v1](../code/v1/) | Jul 2024 | Reference | Fork from Ali's work | Collaborative reference |
| [v2](../code/v2/) | Aug-Dec 2024 | Foundation | IBS + Wake + SR core implementation | Core tracking setup |
| [v3](../code/v3/) | Sep 2024 | Portability | Enclosed portable tracking | Portable deployments |
| [v4](../code/v4/) | Sep 2024 | IBS Benchmark | LineSegmentMap from twiss | IBS validation |
| [v4_bis](../code/v4_bis/) | Oct 2024 | - | Empty placeholder | N/A |
| [v5](../code/v5/) | Sep 18, 2024 | IBS Segmentation | n_segments for continuous IBS | Improved IBS accuracy |
| [v6](../code/v6/) | Nov 11, 2024 | Full Lattice | Complete lattice tracking | Maximum accuracy tracking |
| [v7](../code/v7/) | Nov 19, 2024 | Map Studies | Equivalent LineSegmentMap research | Map optimization |
| [v8](../code/v8/) | Jan 2025 | Benchmarking | Map vs Lattice comparison + XWakes | Validation studies |
| [v9](../code/v9/) | Jan-Feb 2025 | Map Validation | Linear map with IBS | Map parameter optimization |
| [v10](../code/v10/) | Feb 4, 2025 | Wake Benchmark | XWakes vs PyHEADTAIL comparison | Wakefield validation |
| [v11](../code/v11/) | Mar 25, 2025 | Refactoring | Code cleanup & IBS-wake interplay | Clean architecture reference |
| [v12](../code/v12/) | Apr 10, 2025 | Testing | Embedded test framework | Diagnostics & validation |
| [v13](../code/v13/) | Mar-May 2025 | Space Charge | Space charge at 20 GeV injection | Space charge studies |
| [v14](../code/v14/) | Mar 25, 2025+ | Production | Full physics suite (no SC/ramp) | Complete production runs |
| [v15](../code/v15/) | May 7, 2025 | Lattice Production | Systematic physics combinations | Full lattice production |
| [v16](../code/v16/) | May 7, 2025 | Map Production | Map-based production runs | Efficient production |

---

## Development Timeline

### Phase 1: Initial Exploration & Foundation (2023 - Dec 2024)

**v0 - v2: Building Blocks**
- **v0** (2023-2024): Initial xsuite exploration with playground notebooks
- **v1** (Jul 2024): Reference implementation from collaborative work
- **v2** (Aug-Dec 2024): **First major development** - Core IBS, wakefield, and SR implementation with data management

### Phase 2: Map Development & Optimization (Sep 2024 - Nov 2024)

**v3 - v7: Map Exploration**
- **v3** (Sep 2024): Portable tracking functions with enclosed dependencies
- **v4** (Sep 2024): IBS benchmarking with LineSegmentMap from twiss
- **v5** (Sep 18, 2024): **Innovation** - Segmented IBS application (n_segments)
- **v6** (Nov 11, 2024): **Shift to full lattice tracking** - Maximum accuracy approach
- **v7** (Nov 19, 2024): Systematic study of equivalent maps

### Phase 3: Validation & Benchmarking (Jan 2025 - Apr 2025)

**v8 - v12: Comprehensive Validation**
- **v8** (Jan 2025): Map vs Lattice comparison with XWakes
- **v9** (Jan-Feb 2025): Linear map validation with IBS
- **v10** (Feb 4, 2025): **Major wakefield benchmark** - XWakes vs PyHEADTAIL
- **v11** (Mar 25, 2025): Code refactoring and cleanup
- **v12** (Apr 10, 2025): Embedded testing framework

### Phase 4: Production Ready (Mar 2025 - May 2025)

**v13 - v16: Production Implementations**
- **v13** (Mar-May 2025): **Space charge** at injection energy (20 GeV)
- **v14** (Mar 25, 2025+): **Complete physics suite** - Chromaticity, amplitude detuning, jitter, damper
- **v15** (May 7, 2025): **Production lattice tracking** - Systematic physics studies
- **v16** (May 7, 2025): **Production map tracking** - Optimized efficiency

---

## Physics Features Evolution

| Feature | Introduced | Refined | Production |
|---------|-----------|---------|------------|
| **Synchrotron Radiation (SR)** | v2 | v6, v8 | v14, v15, v16 |
| **IBS (Intrabeam Scattering)** | v2 | v4, v5, v9 | v14, v15, v16 |
| **Wakefields** | v2 | v10 | v14, v15, v16 |
| **LineSegmentMap** | v4 | v5, v7, v9 | v16 |
| **Full Lattice Tracking** | v6 | v8 | v14, v15 |
| **XWakes Implementation** | v8 | v10 | v14, v15, v16 |
| **Segmented IBS** | v5 | v9 | - |
| **Space Charge** | v13 | - | v13 |
| **Chromaticity** | v14 | - | v14, v15, v16 |
| **Amplitude Detuning** | v14 | - | v14, v15, v16 |
| **Jitter** | v14 | - | v14, v15, v16 |
| **Transverse Damper** | v14 | - | v14, v15, v16 |

---

## Use Case Guide

### When to Use Each Version:

#### **Starting a New Study**
- **Initial exploration**: Start with [v0](../code/v0/) to understand xsuite basics
- **Quick prototype**: Use [v3](../code/v3/) for portable, self-contained setup
- **Production study**: Use [v15](../code/v15/) or [v16](../code/v16/)

#### **IBS Studies**
- **Basic IBS benchmark**: [v4](../code/v4/) - Pure IBS with LineSegmentMap
- **Advanced IBS**: [v5](../code/v5/) - Segmented IBS for continuous approximation
- **IBS with full lattice**: [v6](../code/v6/) or [v8](../code/v8/)
- **Map optimization**: [v9](../code/v9/) - Finding optimal map parameters

#### **Wakefield Studies**
- **Basic wakefields**: [v2](../code/v2/) - Initial implementation
- **Wake benchmarking**: [v10](../code/v10/) - XWakes vs PyHEADTAIL comparison
- **Production wakes**: [v14](../code/v14/), [v15](../code/v15/), [v16](../code/v16/)

#### **Combined Effects**
- **IBS + Wake interplay**: [v11](../code/v11/)
- **All effects (no SC)**: [v14](../code/v14/), [v15](../code/v15/), [v16](../code/v16/)
- **Space charge studies**: [v13](../code/v13/)

#### **Computational Efficiency**
- **Maximum accuracy** (slower): [v15](../code/v15/) - Full lattice
- **Optimized performance** (faster): [v16](../code/v16/) - Validated map
- **Quick tests**: [v12](../code/v12/) - Embedded test framework

#### **Code Reference**
- **Clean architecture**: [v11](../code/v11/) - Refactored and organized
- **Test framework**: [v12](../code/v12/) - Diagnostic tests
- **Validation examples**: [v8](../code/v8/), [v10](../code/v10/)

---

## Architecture Evolution

### Data Organization

**Early versions (v0-v5)**: Mixed structure, outputs alongside code
**v6-v8**: Introduction of organized directory structure
**v9+**: Standardized structure:
```
vX/
├── _classes/       # Modular class implementations
├── _inputs/        # Input parameters and lattice files
├── _outputs/       # Tracking results
├── _log/           # Simulation logs
└── analysis.ipynb  # Analysis notebooks
```

### Class Structure Evolution

**v2**: Initial `Collective.py` module
**v4-v5**: Introduction of `classes/` directory with `fccee_heb_param.py`
**v6**: Modular separation - radiation, wakefield, IBS, dampers
**v11**: Major refactoring and cleanup
**v14-v16**: Mature utility modules (utilities.py, utilities2.py, etc.)

---

## Key Milestones

1. **v2** - First comprehensive implementation with data management
2. **v5** - Innovation in segmented IBS application
3. **v6** - Transition to full lattice tracking
4. **v8** - XWakes integration
5. **v10** - Major wakefield validation (XWakes vs PyHEADTAIL)
6. **v13** - Space charge implementation
7. **v14** - Complete physics suite (all effects except SC and ramp)
8. **v15/v16** - Production-ready implementations

---

## Technical Approaches Comparison

### Tracking Methods

| Approach | Versions | Pros | Cons | Best For |
|----------|----------|------|------|----------|
| **LineSegmentMap** | v4, v5, v7, v9, v16 | Fast, efficient | Simplified optics | Parameter scans, production runs |
| **Full Lattice** | v6, v8, v14, v15 | Maximum accuracy | Slower | Detailed studies, validation |
| **Segmented Map** | v5 | Continuous IBS | More complex | Improved IBS accuracy |

### IBS Implementation

| Method | Versions | Description |
|--------|----------|-------------|
| **Single kick per turn** | v2, v4 | IBS kick applied once per turn |
| **Segmented kicks** | v5, v9 | IBS distributed across n_segments |
| **Full lattice IBS** | v6, v8, v14, v15 | IBS at each element |

### Wakefield Implementation

| Method | Versions | Description |
|--------|----------|-------------|
| **CSV wake functions** | v2, v4, v5 | Wake from CSV files (Cu round pipe) |
| **XWakes** | v8, v10, v14, v15, v16 | Modern xsuite wake implementation |
| **PyHEADTAIL comparison** | v10 | Validation against PyHEADTAIL |

---

## Production Recommendations (As of May 2025)

### For Production Simulations:

1. **Full Physics, Maximum Accuracy**: Use [v15](../code/v15/)
   - Full lattice tracking
   - All collective effects
   - Comprehensive diagnostics
   - Systematic physics combinations

2. **Full Physics, Optimized Performance**: Use [v16](../code/v16/)
   - Validated map-based tracking
   - All collective effects
   - Faster execution
   - Suitable for parameter scans

3. **Space Charge Studies**: Use [v13](../code/v13/)
   - Specialized for space charge at injection (20 GeV)

### For Development/Testing:

1. **Testing New Features**: Use [v12](../code/v12/)
   - Embedded test framework
   - Portable test cases

2. **Code Reference**: Use [v11](../code/v11/)
   - Clean, refactored code
   - Well-organized structure

---

## File Structure Standards (v9+)

All recent versions follow this structure:

```
vX/
├── README.md                    # Version-specific documentation
├── content.md                   # Detailed file listing (when present)
├── _classes/                    # Python class modules
│   ├── utilities*.py           # Utility functions and classes
│   └── (other modules)
├── _inputs/                     # Input parameters
│   ├── parameters.json         # Parameter configurations
│   └── lattice files
├── _outputs/                    # Tracking results
│   └── *.json, *.h5           # Output data files
├── _log/                        # Simulation logs
├── single_track_*.py           # Main tracking scripts
├── single_track_*.sh           # Job submission scripts
└── analysis.ipynb              # Analysis notebooks
```

---

## Quick Start Guide

### New to the Project?
1. Read this summary
2. Check [v0](../code/v0/) README for xsuite basics
3. Review [v2](../code/v2/) README for core concepts
4. Jump to [v15](../code/v15/) or [v16](../code/v16/) for current production code

### Need to Understand a Specific Feature?
- **IBS**: v4 → v5 → v9
- **Wakefields**: v2 → v8 → v10
- **Full Lattice**: v6 → v8 → v15
- **Map Tracking**: v4 → v7 → v9 → v16
- **Space Charge**: v13

### Starting New Simulations?
- **Full accuracy**: Clone [v15](../code/v15/) structure
- **Fast scans**: Clone [v16](../code/v16/) structure
- **Custom setup**: Start from [v11](../code/v11/) (cleanest code)

---

## Version Dependencies & Relationships

```
v0 (exploration)
 └─> v1 (reference) ──┐
                      │
 ┌────────────────────┘
 │
 v2 (foundation) ──> v3 (portability)
 │
 ├──> v4 (IBS map) ──> v5 (segmented IBS)
 │                      │
 │                      └──> v7 (map studies)
 │                            │
 │                            └──> v9 (map validation)
 │                                  │
 └──> v6 (full lattice) ──> v8 (benchmark) ──> v10 (wake benchmark)
                             │                  │
                             └──────────────────┴──> v11 (refactor)
                                                      │
                                                      ├──> v12 (testing)
                                                      │
                                                      ├──> v13 (space charge)
                                                      │
                                                      └──> v14 (production base)
                                                           │
                                                           ├──> v15 (lattice prod)
                                                           │
                                                           └──> v16 (map prod)
```

---

## Additional Resources

- Main project README: [../README.md](../README.md)
- Input data: [../input_data/](../input_data/)
- Results archive: [../results/](../results/)
- Environment setup: [../XS.yml](../XS.yml), [../conda_list_xsuite.yml](../conda_list_xsuite.yml)

---

## Version Naming Convention

- **vX**: Sequential version number indicating chronological development
- **vX_bis**: Alternative implementation or variant of version X (e.g., v4_bis)

---

## Contact & Contribution

**Author:** Adnan Ghribi
**Institution:** FCC-ee collaboration
**Focus:** High Energy Booster collective effects and single bunch instabilities

For questions about specific versions, refer to the individual README.md files in each version directory.

---

*This summary was last updated: December 9, 2025*
