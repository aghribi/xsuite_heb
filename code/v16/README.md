### Date of creation
May 7, 2025

### Author
Adnan Ghribi

### Summary
Map-based tracking version for production simulations with different collective effects combinations (excluding space charge). Optimized for computational efficiency while maintaining physics accuracy through validated map approximations.

# Content
- `_classes/` - Utility modules for map-based tracking
- `_inputs/` - Input parameter configurations
- `_results/` - Results directory for tracking outputs
- `single_track_map.py` - Map-based tracking implementation
- `single_track_xsuite2.py` - Alternative tracking script
- `single_track_xsuite_gpu.py` - GPU-optimized version
- Shell scripts for different configurations:
  - `single_track_map.sh` - Map-based tracking submission
  - `single_track_xsuite1000.sh` - Specific physics combination

# Key Focus
**Efficient Map-Based Production**: Uses validated equivalent LineSegmentMap (from v7-v10 benchmarking) for faster production runs while maintaining agreement with full lattice tracking results.

# Approach
This version leverages the map vs lattice benchmarking completed in v8-v10, using the optimized map representation for:
- Faster execution (10-100x speedup vs full lattice)
- Parameter scans and optimization studies
- Long-term tracking studies
- Statistical ensembles

# Physics Implementation
Map-based tracking with collective effects:
- ✅ Synchrotron Radiation
- ✅ Wakefields (via validated map)
- ✅ IBS (via validated map)
- ✅ Transverse damper
- ✅ Jitter

# Advantages over Full Lattice (v6, v15)
- **Speed**: 10-100x faster for equivalent physics
- **Memory**: Reduced memory footprint
- **Scalability**: Enables longer tracking and larger ensembles
- **Validated**: Agreement with full lattice demonstrated in v8-v10

# Done
- [x] Map-based tracking framework established
- [x] GPU optimization implemented
- [x] Basic physics combinations operational

# To do
- [ ] Add flexible option to switch between lattice and map tracking
- [ ] Integrate space charge effects (from v13)
- [ ] Complete systematic wake + IBS + jitter combination studies
- [ ] Add automated comparison with lattice results
- [ ] Document optimal map parameters for different scenarios

# Usage
```bash
# Run map-based tracking
sbatch single_track_map.sh

# GPU acceleration
python single_track_xsuite_gpu.py
```

# Relationship to Other Versions
- **Builds on**: v7-v10 (map validation and optimization)
- **Parallel to**: v15 (same physics, different tracking method)
- **Advantage**: Computational efficiency for production runs
- **Use case**: Parameter scans, long-term tracking, ensemble studies

# Significance
Provides computationally efficient tool for production studies while maintaining physics fidelity through validated map approximation. Ideal for studies requiring many runs or long tracking times.
