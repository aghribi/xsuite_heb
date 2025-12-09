### Date of creation
March 25, 2025 - Continued development

### Author
Adnan Ghribi

### Summary
Advanced production version building upon v11 with comprehensive collective effects implementation. Major milestone: all planned physics effects (except space charge and ramp) are now integrated - chromaticity, amplitude detuning, jitter, transverse damper, and increased particle number.

# Content
- `_classes/` - Refined utility classes (utilities.py, utilities2.py, utilities3.py, utilities5.py)
- `_inputs/` - Complete input parameter sets for production runs
- `.results/` - Results directory for tracking outputs
- `single_track_xsuite.py` - Main single-particle tracking script
- `single_track_xsuite2.py` - Alternative tracking implementation
- Shell scripts for job submission
- `tests.ipynb` - Testing and validation notebook
- Compiled GPU/CPU kernels

# Key Achievements
**Complete Physics Package**: This version represents the most complete implementation of collective effects for FCC-ee HEB, incorporating all major effects needed for realistic beam dynamics studies.

# Implemented Physics Effects
- ✅ **IBS (Intrabeam Scattering)** - Full implementation
- ✅ **Wakefields** - Optimized (400 slices for XWakes, 300 for XPyHEADTAIL)
- ✅ **Synchrotron Radiation** - Quantum excitation included
- ✅ **Chromaticity** - Second-order momentum dependence
- ✅ **Amplitude Detuning** - Nonlinear beam dynamics
- ✅ **Jitter** - Orbit and energy fluctuations
- ✅ **Transverse Damper** - Active feedback system
- ✅ **Enhanced Statistics** - Np = 2.7×10¹⁰ particles (increased from 2.4×10¹⁰)
- ✅ **Momenta & Metadata** - Complete output data structure

# Code Organization
Clean, production-ready structure with:
- Modular utility classes for different functionality levels
- Comprehensive input configuration system
- Structured output with full metadata
- Optimized for both CPU and GPU execution

# Done
- [x] IBS-wake interplay implementation
- [x] Clean, refactored code base
- [x] Structured output system
- [x] Momenta and metadata in outputs
- [x] Increased particle number to 2.7×10¹⁰
- [x] Chromaticity effects integrated
- [x] Amplitude detuning implemented
- [x] Jitter simulation added
- [x] Transverse damper operational

# To do
- [ ] Add space charge effects (@20GeV) - See v13 for standalone implementation
- [ ] Implement energy ramp (aligned with ramp strategy)

# Significance
This version represents the culmination of the development path from v0 through v13, providing a complete, validated tool for FCC-ee HEB collective effects studies. Ready for production physics studies and benchmarking against other codes.