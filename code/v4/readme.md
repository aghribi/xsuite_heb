### Date of creation
September 2024

### Author
Adnan Ghribi

### Summary
This folder contains code development for collective effects studies of the FCC-ee high energy booster. Focus on IBS benchmarking with improved LineSegmentMap implementation built from lattice twiss parameters.

# Content
- Multiple dated JSON output files (Sept-Oct 2024) containing tracking results
- Compiled C files (OpenCL/CUDA kernels)
- `classes/` - Contains `fccee_heb_param.py` and other class definitions
- Various test notebooks and analysis scripts
- Configuration files for parameter scans

# Key Features
- LineSegmentMap built from twiss of the lattice (using average optical functions)
- IBS-focused benchmarking (wake effects stripped out for clean comparison)
- Extensive simulation campaign with multiple configurations
- GPU acceleration support
- Systematic parameter variation studies

# Technical Improvements
- More accurate LineSegmentMap construction using twiss parameters
- Better representation of lattice optics in the simplified map
- Clean IBS implementation without wake interference for benchmarking

# Output Files
JSON files timestamped with format: YYYYMMDDHHH_MM.json containing:
- Tracking results and beam evolution
- Statistical data
- Configuration metadata

# Done
- [x] LineSegmentMap built from lattice twiss (average values)
- [x] Wake effects stripped out for IBS benchmarking
- [x] Systematic parameter scans completed
- [x] Multiple tracking configurations tested

# To do
- [ ] Compare IBS results with theoretical predictions
- [ ] Validate against MADX simulations
- [ ] Document optimal parameters for different scenarios