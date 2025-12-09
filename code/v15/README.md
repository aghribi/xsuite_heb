### Date of creation
May 7, 2025

### Author
Adnan Ghribi

### Summary
Production simulation suite for systematic physics studies with different combinations of collective effects (excluding space charge). Includes comprehensive Hamiltonian analysis and phase space diagnostics for resonance studies.

# Content
- `_classes/` - Evolved utility modules (utilities5.py, utilities51.py, utilities52.py, utilities53.py)
- `_inputs/` - Comprehensive input parameter library
- `_results/` - Organized results directory for different run configurations
- `single_track_xsuite.py` - Main tracking script with configurable physics options
- `single_track_xsuite_gpu.py` - GPU-optimized tracking
- Multiple shell scripts for different physics combinations:
  - `single_track_xsuite0000.sh` - Baseline (SR only)
  - `single_track_xsuite1000.sh` - SR + Wake
  - `single_track_xsuite1100.sh` - SR + Wake + IBS
  - `single_track_xsuite1110.sh` - SR + Wake + IBS + Damper
  - `single_track_xsuite1111.sh` - SR + Wake + IBS + Damper + Jitter
- `hamiltonians.ipynb` - Hamiltonian analysis and phase space visualization
- `tests.ipynb` - Testing and validation notebook

# Key Focus
**Production Run Matrix**: Systematic exploration of different physics combinations to understand individual and combined effects on beam dynamics. Enables isolation of specific physics contributions.

# Physics Combinations Implemented

## Completed Run Configurations
1. ✅ **SR Only** - Baseline with synchrotron radiation
2. ✅ **SR + Jitter** - Radiation with orbit/energy fluctuations
3. ✅ **SR + Wake** - Radiation plus wakefield effects
4. ✅ **SR + Wake + IBS** - Three-way interplay
5. ✅ **SR + Wake + IBS + Damper** - With active feedback
6. ✅ **SR + Wake + IBS + Damper + Jitter** - Full physics (no space charge)

# Hamiltonian Analysis
The `hamiltonians.ipynb` notebook provides advanced diagnostics:
- **Kobayashi Hamiltonian** - 3rd order resonance analysis
- Phase space portraits with separatrices
- Equipotential contours
- Virtual sextupole strength calculations
- Particle loss mechanisms near resonances

# Run Configuration System
Flexible input system allowing the same Python code to run different physics scenarios by passing configuration parameters through shell scripts.

# Usage
```bash
# Run specific physics combination
sbatch single_track_xsuite1111.sh  # Full physics
sbatch single_track_xsuite1000.sh  # SR + Wake only

# GPU acceleration available
python single_track_xsuite_gpu.py
```

# Done
- [x] Flexible configuration system implemented
- [x] All SR-based combinations completed
- [x] SR + jitter studies
- [x] SR + wake benchmarking
- [x] SR + wake + IBS interplay
- [x] SR + wake + IBS + damper integration
- [x] Full physics combination (SR + wake + IBS + damper + jitter)
- [x] Hamiltonian analysis tools
- [x] GPU optimization

# Analysis Tools
- Phase space diagnostics
- Resonance analysis
- Separatrix calculations
- Dynamic aperture studies
- Loss mechanisms investigation

# Significance
This version provides a systematic framework for understanding collective effects in isolation and combination, essential for identifying dominant effects and validating models.
