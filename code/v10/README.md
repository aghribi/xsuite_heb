### Date of creation
February 4, 2025

### Author
Adnan Ghribi

### Summary
Major benchmarking version dedicated to comparing map vs lattice tracking with wakefield effects. Comprehensive validation of different wakefield implementations (XWakes vs PyHEADTAIL) and their integration with IBS.

# Content
- `_classes/` - Organized class structure for tracking modules
- `_inputs/` - Input parameters, lattice files, and wake function data
- `_outputs/` - Comprehensive output directory with tracking results
- `_log/` - Simulation log files
- `analysis.ipynb` - Detailed analysis notebook with comparisons and plots
- `comp_phd.ipynb` - PyHEADTAIL comparison notebook
- Multiple tracking scripts for different configurations
- Shell scripts (`.sh` files) for job submission
- `functions_v3_9.py` - Utility and analysis functions

See [content.md](content.md) for detailed file structure.

# Key Focus
**Wakefield Benchmarking**: Systematic comparison of different wakefield implementations and validation of map-based approach for wakefield studies.

# Usage
```bash
python map_xw_ibs.py ibs wake
```

Parameters:
- `ibs`: 1 = IBS active, 0 = IBS not active
- `wake`:
  - 0 = wake not active
  - 1 = wake active through XWakes
  - 2 = wake active through PyHEADTAIL in xsuite (transverse + longitudinal in one file)
  - 3 = wake active through PyHEADTAIL in xsuite (transverse + longitudinal in two files)

# Major Achievements

## IBS Studies
- [x] IBS equivalent line segment map validated => agreement with full lattice
- [x] Map-based IBS implementation verified

## Wakefield Benchmarking
- [x] XSuite vs PyHEADTAIL (pure) benchmark => excellent agreement
- [x] XSuite vs PyHEADTAIL (in xsuite) benchmark => longitudinal emittance difference identified
- [x] Multiple wakefield implementations tested and compared

# To do
- [ ] IBS-wake interplay studies (clean baseline without amplitude detuning, chromaticity, jitter)
- [ ] Code refactoring and cleanup
- [ ] Enhanced outputs with momenta and metadata
- [ ] Increase particle number: Np = 2.4e10 → 2.7e10 for z-mode baseline
- [ ] Add chromaticity effects
- [ ] Add amplitude detuning
- [ ] Add jitter simulation
- [ ] Implement transverse damper
- [ ] Add space charge effects (@20GeV)
- [ ] Implement energy ramp (aligned with ramp strategy)