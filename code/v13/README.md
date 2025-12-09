### Date of creation
March 25, 2025 (latest update: May 2025)

### Author
Adnan Ghribi

### Summary
Specialized version dedicated to space charge effects investigation for FCC-ee HEB. Implementation based on inputs and collaboration with Antoine Chance. Focus on space charge at low energy (20 GeV injection).

# Content
- `_inputs/` - Input parameters including space charge configurations
- `notebook_spacecharge.ipynb` - Comprehensive space charge analysis notebook
- `space_charge.ascii` - Space charge data file
- `output_statistics_temp.h5` - Large HDF5 output file (~75 MB) with tracking statistics

See [content.md](content.md) for detailed file structure.

# Key Focus
**Space Charge Implementation**: Investigation and implementation of space charge effects at injection energy (20 GeV) where beam density is highest and space charge forces are most significant.

# Physics Context
At 20 GeV injection energy:
- Smaller beam energy reduces relativistic factors
- Space charge forces are more significant
- Critical for understanding beam dynamics during injection
- Important for emittance preservation

# Implementation
- Space charge kick integration in tracking
- PIC (Particle-In-Cell) or frozen space charge models
- Parameter optimization for space charge grid
- Validation against theoretical predictions

# Collaboration
Work based on inputs from Antoine Chance, incorporating expertise on space charge modeling for electron machines.

# Analysis
The `notebook_spacecharge.ipynb` contains:
- Space charge parameter studies
- Effect on beam emittances
- Tune shift calculations
- Validation and benchmarking

# Done
- [x] Space charge implementation framework
- [x] Initial parameter studies
- [x] Data collection and analysis
- [x] Notebook with comprehensive analysis

# To do
- [ ] Optimize space charge grid parameters
- [ ] Compare with analytical space charge tune shift formulas
- [ ] Study space charge effects across energy ramp
- [ ] Validate against measurements or other simulation codes
- [ ] Integrate with IBS and wakefield studies

# Significance
Space charge is a critical effect at injection energy. This version enables comprehensive studies of its impact on FCC-ee HEB beam dynamics.
