### Date of creation
September 18, 2024

### Author
Adnan Ghribi

### Summary
This folder contains code development for collective effects studies of the FCC-ee high energy booster, focusing on IBS benchmarking with class-based architecture. Key innovation: introducing n_segments to split the LineSegmentMap into multiple parts with IBS kicks applied in between for improved accuracy.

# Content
- `classes/` - Object-oriented implementation with `fccee_heb_param.py` and tracking classes
- `ibs_benchmark_9.ipynb` - IBS benchmarking notebook (version 9)
- `ibs_benchmark_10.ipynb` - Advanced IBS benchmarking (version 10)
- `other_files/` - Supporting data and reference files

# Key Innovation
**Segmented IBS Application**: The LineSegmentMap is split into n_segments, with IBS kicks applied between each segment. This provides a more realistic continuous representation of IBS effects throughout the ring rather than a single-point kick.

# Technical Approach
1. Divide the ring into n equal segments
2. Track through each segment
3. Apply IBS kick between segments
4. This mimics the continuous nature of IBS more accurately

# Benchmarking Focus
- Comparison with theoretical IBS growth rates
- Validation against MADX/MAD-X simulations
- Systematic studies of segment number effects
- Class-based architecture for better code organization

# Done
- [x] Implemented segmented LineSegmentMap
- [x] IBS kick application between segments
- [x] Class-based code structure
- [x] Benchmarking notebooks completed

# To do
- [ ] Optimize number of segments for accuracy vs performance
- [ ] Compare with full lattice tracking
- [ ] Document best practices for segment selection