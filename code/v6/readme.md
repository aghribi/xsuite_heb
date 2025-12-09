### Date of creation
November 11, 2024

### Author
Adnan Ghribi

### Summary
Major development version focusing on full lattice tracking (without LineSegmentMap simplification) with modular implementation of collective effects. Class-based architecture with separate modules for radiation, wakefield, IBS, and dampers.

# Content
- `classes/` - Modular class structure:
  - `fccee_heb_param.py` - FCC-ee HEB parameters
  - `track.py` - Main tracking class with collective effects
- Shell scripts (`track_*.sh`) - Job submission scripts for different configurations
- Test notebooks for analysis
- SLURM output logs

# Key Features
**Full Lattice Tracking**: Unlike previous versions using LineSegmentMap, this version tracks through the complete lattice with all elements, providing maximum accuracy at the cost of computational time.

# Modular Architecture
The code is organized into separate functional modules:
- **Radiation**: Synchrotron radiation (quantum excitation)
- **Wakefield**: Short-range and long-range wakefields
- **IBS**: Intrabeam scattering kick
- **Damper**: Transverse and longitudinal damping systems

# Tracking Options
Scripts available for different physics combinations:
- Full physics (IBS + wake + SR + damper)
- IBS only
- Wake only
- SR only
- Various combinations

# Done
- [x] [2024-11-11/12] Re-organized in classes with function separation: radiation, wakefield, IBS, damper
- [x] [2024-11-14] Corrected OMP implementation with CPU context for twiss before radiation
- [x] [2024-11-15] Implemented IBS reflection at s=min(dx) from Feynman implementation
- [x] [2024-11-15] Removed particles monitor (memory optimization)
- [x] [2024-11-15] Created separate scripts for different physics combinations

# Performance Optimizations
- Removed turn-by-turn particle monitors to reduce memory usage
- OpenMP parallelization support
- Optimized twiss calculations

# To do
- [ ] Further performance optimization for long tracking runs
- [ ] Add comprehensive analysis notebooks
- [ ] Document optimal configurations for different study cases