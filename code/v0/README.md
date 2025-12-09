### Date of creation
2023-2024 (Early development)

### Author
Adnan Ghribi

### Summary
This folder contains the earliest exploratory work with xsuite for FCC-ee High Energy Booster (HEB) simulations. It includes initial playground notebooks testing various collective effects features.

# Content
- `xsuite_playground5.ipynb` - Main notebook exploring xsuite tracking capabilities
- `xsuite_playground3.ipynb` - Additional exploration notebook
- `playground4.ipynb` - Testing and development notebook
- `acceleration_filamentation.ipynb` - Beam filamentation studies
- `test.ipynb` - Simple test notebook
- `mon_mean_mode.h5` - Data file from mean mode synchrotron radiation tracking

# Key Features Explored
- Lattice import from MADX (FCCee_heb mode Z)
- Particle reference definition and tracking setup
- Synchrotron radiation implementation:
  - Mean mode (average power loss without quantum fluctuations)
  - Quantum mode (with stochastic fluctuations)
- Space charge beam elements (SpaceChargeBiGaussian)
- Different tracking contexts (CPU, CUPY/GPU)
- Turn-by-turn monitoring and data saving
- Twiss parameter calculations with energy loss and damping

# Context Selection
- ContextCpu for local CPU execution
- ContextCupy for GPU acceleration (Tesla T4 tested)
- ContextPyopencl for OpenCL

# Usage
This is exploratory code. Main workflows demonstrated in Jupyter notebooks:
1. Import/convert lattice from MADX
2. Configure synchrotron radiation (mean or quantum mode)
3. Generate particle distributions
4. Track with turn-by-turn monitoring
5. Save results to HDF5 files

# Status
Early development stage - proof of concept and feature exploration.
