### Date of creation
January 2025

### Author
Adnan Ghribi

### Summary
Benchmarking version focusing on comparing linear map tracking vs full lattice tracking with IBS effects. Continuation of v6 with added XWakes implementation and systematic validation studies.

# Content
- `analysis.ipynb` - Comprehensive analysis notebook comparing map and lattice results
- `classes/` - Updated class implementations with improved collective effects
- Tracking scripts for different configurations:
  - `lattice_ibs_*.py` - Full lattice tracking with IBS
  - `line_lattice_ibs_*.py` - Line-based lattice tracking
  - `line_map_*.py` - Map-based tracking with various options
- Shell scripts for HPC job submission
- Multiple JSON output files with timestamped tracking results
- `Booster_parameter_table.json` - Parameter configuration file

# Key Features
**Map vs Lattice Benchmarking**: Systematic comparison between simplified map tracking and full lattice tracking with IBS to validate the map approach and establish accuracy.

# Major Improvements over v6
- XWakes integration for wakefield calculations
- Fixed argument passing for wake and damper modules
- In-situ emittance calculations replacing memory-intensive monitors
- Better memory management
- Improved tracking performance

# Benchmarking Studies
1. **Lattice with IBS**: Full lattice tracking including IBS effects
2. **Map with IBS**: Equivalent map tracking with IBS
3. **Comparison Analysis**: Emittance evolution, growth rates, equilibrium values
4. **MADX Validation**: Comparison with MADX/Barbara's simulation results

# Analysis Results
The analysis.ipynb notebook shows:
- Horizontal emittance (εx) evolution comparison
- Vertical emittance (εy) evolution comparison
- Energy spread (σe) evolution comparison
- Map vs lattice agreement quantification
- Validation against MADX theoretical predictions

# Done
- [x] [2025-01-XX] Added XWakes wakefield implementation
- [x] Debugged argument passing for wake and damper modules
- [x] Replaced emittance monitor with in-situ calculations
- [x] [2024-11-11/12] Re-organized in classes with function separation
- [x] [2024-11-14] Corrected OMP implementation with CPU context
- [x] [2024-11-15] Implemented IBS at s=min(dx) from Feynman
- [x] [2024-11-15] Removed memory-intensive particles monitor
- [x] [2024-11-15] Created separate scripts for different physics combinations
- [x] Completed map vs lattice benchmarking

# To do
- [ ] Clean export functions
- [ ] Add momenta export functionality
- [ ] Document optimal map parameters based on benchmarking results
