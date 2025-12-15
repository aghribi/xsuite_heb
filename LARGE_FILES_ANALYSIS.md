# Large Files Analysis

Generated: 2025-12-15

## Summary

This document identifies large files in the repository for cleanup/exclusion decisions.

## Version Directory Sizes

```
1.4G    code/v10
455M    code/v4
452M    code/v9
417M    code/v7
242M    code/v3
112M    code/v15
105M    code/v8
96M     code/v2
89M     code/v13
67M     code/v6
60M     code/v16
51M     code/v12
39M     code/v1
29M     code/v11
24M     code/v14
9.0M    code/v5
1.2M    code/v0
```

## Large Files by Type

### HDF5 Files (.h5)
- **Largest**: `code/test_script/bunch_coordinates.h5` (320M)
- **Many 80-90MB files** in `results/results_criann/`
- **Multiple 5-15MB files** across various version directories

### JSON Files (.json)
- **31M**: `code/v4/mon.json`
- **30M**: `code/v4/for_adnan/line.txt`
- **28M**: `code/v4/line_output_slicing2.json`
- **Multiple 12-15MB** map and lattice files in v9, v10

### Archive Files
- **629KB**: `code/test_script.zip`
- Various smaller zip files

### TFS Files
- **22M**: `input_data/optics/fcc-ee-heb/optics/4IPs/optics_PA31/FCCee_heb_modeZ.tfs`

## Recommendations

### Files to Consider Excluding from Git

1. **Output/Result Files** (can be regenerated):
   - All `_outputs/*.h5` files in version directories
   - All `results/results_criann/**/*.h5` files
   - All `results/results_bench/**/*.h5` files
   - Temporary files: `*_temp.h5`, `output_statistics_temp.h5`

2. **Large Intermediate Files**:
   - `code/test_script/bunch_coordinates.h5` (320M)
   - Large `.json` map files in `_outputs/` directories

3. **Generated/Derived Files**:
   - Files in `_log/` directories
   - Temporary analysis outputs

### Files to Keep in Git

1. **Input Configuration**:
   - Parameter files in `_inputs/`
   - Lattice definition files (may be large but essential)
   - Configuration JSONs for reproducibility

2. **Source Code**:
   - All `.py` files
   - All `.sh` scripts
   - All `.ipynb` notebooks (though consider clearing outputs)

3. **Documentation**:
   - All `.md` files
   - README files

4. **Small Reference Data**:
   - Essential input data files < 5MB

## Proposed .gitignore Additions

```gitignore
# Large output files
**/_outputs/*.h5
**/_outputs/*.hdf5
**/_log/*.log
**/_log/*.txt
**/output_*_temp.h5
**/output_statistics_temp*.h5
**/bunch_coordinates.h5

# Large result files
results/**/*.h5
results/**/*.hdf5

# Large generated map files (>10MB)
**/*map*.json
!**/_inputs/*map*.json

# Temporary files
**/*_temp.h5
**/*_temp.json
**/delete_me/
**/delete_me*/

# Large test files
code/test_script/*.h5
code/test_script/*.json

# OS files
.DS_Store
**/.DS_Store
**/.ipynb_checkpoints/
```

## Git LFS Candidates

If you want to keep some large files versioned but not bloat the repository:

1. Essential large input files (> 10MB):
   - Lattice files
   - Optics files
   - Reference data

2. Benchmark results that need to be preserved

## Total Estimated Space Savings

- Excluding all .h5 output files: ~2-3GB
- Excluding large JSON maps: ~500MB
- Total potential reduction: ~3-4GB

This would reduce repository size significantly and make cloning/pushing much faster.
