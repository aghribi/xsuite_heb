### Date of creation
July 2024

### Author
Adnan Ghribi

### Summary
This folder contains forked code from Ali's work on FCC-ee collective effects studies. It serves as a reference implementation and starting point for the development workflow.

# Content
- `UPDATED/` - Main folder containing:
  - `MAIN_FILE.py` - Main execution script
  - `elements.py` - Beam elements definitions
  - `Code/` - Core implementation modules
  - `Input_data/` - Input parameters and lattice files
  - `Results/` - Output directory for simulation results
  - `Submit_files/` - Job submission scripts for cluster execution

# Purpose
Reference implementation from collaborative work, providing:
- Environment setup instructions (XSuite, PyHEADTAIL, sixtracktools)
- PyOpenCL context configuration for GPU acceleration
- Working code structure for FCC-ee HEB simulations
- Baseline for further development in subsequent versions

# Dependencies
See `UPDATED/README.md` for detailed installation instructions:
- XSuite ecosystem
- PyHEADTAIL
- sixtracktools
- PyOpenCL (for GPU contexts)
- CuPy (for CUDA support)

# Usage
This version is primarily for reference. Active development continues in subsequent versions (v2 onwards).

# Notes
Forked from: `/eos/project-f/fcc-ee-ce/Ali/UPDATED`
