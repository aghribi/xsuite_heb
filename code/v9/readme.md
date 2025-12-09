### Date of creation
January-February 2025

### Author
Adnan Ghribi

### Summary
Detailed investigation of linear map equivalents of the full lattice with IBS implementation. Focus on finding optimal map parameters and validating map-based tracking approaches.

# Content
- `_inputs/` - Input parameter files and lattice data
- `_outputs/` - Organized output directory with tracking results
- `_log/` - Log files from simulation runs
- `analysis.ipynb` - Comprehensive analysis notebook
- Multiple tracking scripts:
  - `lattice_ibs_*.py` - Full lattice tracking
  - `map_ibs_*.py` - Map-based tracking variations
- Shell scripts for job submission

# Research Focus
**Linear Map Investigation**: Systematic study to develop and validate linear map approximations of the full lattice that accurately reproduce IBS effects while reducing computational cost.

# Key Studies
- Comparison of different map approximations
- Parameter sensitivity analysis
- IBS accuracy in map vs lattice
- Computational performance optimization
- Dispersion and beta function effects

# Tracking Variations
Multiple map implementations tested:
- `map_ibs_0.py` - Baseline map with IBS
- `map_ibs_0_dx.py` - Dispersion variations
- `map_ibs_0_drx.py` - Relative dispersion studies
- `map_ibs_0_bis*.py` - Alternative implementations
- `map_ibs_1_bis*.py` - Advanced variants

# Results
Analysis shows agreement between optimized map and full lattice for IBS studies, enabling faster simulations for parameter scans.

# Done
- [x] Multiple map implementations tested
- [x] Systematic comparison with lattice tracking
- [x] Analysis framework established
- [x] Optimal map parameters identified

# To do
- [ ] Document recommended map parameters
- [ ] Extend to wakefield studies
- [ ] Performance benchmarking