### Date of creation
November 19, 2024

### Author
Adnan Ghribi

### Summary
Research version dedicated to investigating equivalent LineSegmentMap representations of the FCC-ee HEB lattice. Focus on finding optimal simplified maps that accurately reproduce IBS and wakefield effects while maintaining computational efficiency.

# Content
- Multiple JSON output files with beta function scan results (betx variations from 25m to 75m)
- `classes/` - Class implementations for map studies
- Analysis notebooks and tracking scripts
- Parameter scan data files
- Compiled kernels

# Research Focus
**Equivalent Map Investigation**: Systematic study to find a LineSegmentMap that best represents the full lattice behavior for collective effects simulations. This involves varying optical functions (beta functions, dispersion) to match the dynamics of the real lattice.

# Key Studies
- Beta function optimization (βx from 25m to 75m, βy fixed at 50m)
- Dispersion variations (dx scans from 0.10m to 0.16m)
- Comparison of map vs full lattice tracking
- IBS and wakefield accuracy assessment

# Methodology
1. Create simplified maps with different optical parameters
2. Track with IBS and/or wakefields
3. Compare emittance evolution with full lattice
4. Identify optimal map parameters

# Output Files
JSON files named by parameter: `betx_XX_bety_YY.json` or `dx_XXX_betx_YY.json`
- Contains tracking results for each configuration
- Allows systematic comparison of different map approximations

# Done
- [x] Systematic beta function scans
- [x] Dispersion parameter studies
- [x] Comparison framework established
- [x] Multiple parameter combinations tested

# To do
- [ ] Identify optimal map parameters
- [ ] Validate against full lattice for production runs
- [ ] Document recommendations for map-based studies
