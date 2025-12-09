### Date of creation
August-December 2024

### Author
Adnan Ghribi

### Summary
Major development version implementing core tracking functionality for FCC-ee HEB collective effects studies. This version establishes the foundation for IBS, wakefield, and synchrotron radiation simulations with proper data management.

# Content
- Python tracking scripts (various dated versions)
- `Collective.py` - Collective effects module
- `classes/` - Object-oriented implementation
- Test notebooks (`test3.ipynb`, `tests2.ipynb`, `imports_tests.ipynb`)
- Wake function CSV files (Cu round pipe, various dimensions)
- IBS benchmark data and comparison with theoretical predictions
- Output statistics files (HDF5 format)
- Quantum excitation PNG outputs showing emittance evolution

# Key Features Implemented
- LineSegmentMap definition for efficient tracking
- Quantum synchrotron radiation with stochastic fluctuations
- Intrabeam scattering (IBS) kick implementation
- Wakefield kick integration
- Modular input/output configuration system
- Tracking function encapsulation
- Beam momenta calculations
- HDF5-based statistics storage

# Done
- [x] Writing input functions
- [x] Defining linesegmentmap
- [x] Adding quantum SR
- [x] Adding IBS kick
- [x] Adding wake kick
- [x] Configuring inputs
- [x] Configuring outputs
- [x] Enclosing in a tracking function
- [x] Adding momenta calculation
- [x] Saving statistics in external hdf5 file

# To be done
- [ ] Change tracking function into a class as a way to recover all variables afterwards
- [ ] Save momenta to external hdf5 files
- [ ] Re-work the system files and paths
- [ ] Check IBS kick behaviour and compare with theoretical growth rates and MADX simulations

# Results
Contains benchmarking plots comparing quantum vs non-quantum excitation effects on beam emittances.
