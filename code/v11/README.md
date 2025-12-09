### Date of creation
March 25, 2025

### Author
Adnan Ghribi

### Summary
Code refactoring and cleanup version focusing on organizing classes, inputs, and outputs into a clean, maintainable structure. Implementation of IBS-wake interplay studies with optimized parameters.

# Content
- `_classes/` - Refactored and cleaned class implementations
- `_inputs/` - Organized input parameter files
- `_outputs/` - Structured output directory
- `_log/` - Simulation logs
- Multiple tracking scripts with clean architecture
- Shell scripts for job submission

See [content.md](content.md) for detailed file structure.

# Key Focus
**Code Quality and Organization**: Refactoring previous implementations into clean, well-organized code structure while implementing IBS-wake interplay studies.

# Major Improvements
- Clean, modular class architecture
- Organized input/output structure
- Improved code readability and maintainability
- Standardized file naming conventions
- Better separation of concerns

# Physics Studies
- IBS-wake interplay implementation (baseline without amplitude detuning, chromaticity, jitter)
- Optimized nslices for wake calculations:
  - XWakes: 400 slices
  - XPyHEADTAIL: 300 slices

# Done
- [x] IBS-wake interplay studies completed
- [x] Optimized wake slice numbers (400 for XWakes, 300 for XPyHEADTAIL)
- [x] Code refactoring and cleanup
- [x] Clean, organized class structure
- [x] Structured output system

# To do
- [ ] Add momenta and metadata to outputs
- [ ] Increase particle number: Np = 2.4e10 → 2.7e10 for z-mode baseline
- [ ] Add chromaticity effects
- [ ] Add amplitude detuning
- [ ] Add jitter simulation
- [ ] Implement transverse damper
- [ ] Add space charge effects (@20GeV)
- [ ] Implement energy ramp (aligned with ramp strategy)

# Significance
This version establishes a clean code base for production studies, with well-organized structure enabling easier maintenance and future development.