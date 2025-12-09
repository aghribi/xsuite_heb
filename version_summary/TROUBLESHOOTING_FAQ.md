# Troubleshooting & FAQ - FCC-ee HEB Xsuite Versions

## Frequently Asked Questions

### General Questions

**Q: Which version should I use for my research?**

A: It depends on your needs:
- **Production simulations**: v15 (full lattice) or v16 (map-based)
- **IBS studies**: v4, v5, or v9
- **Wakefield studies**: v10
- **Space charge**: v13
- **Learning the code**: v11 (cleanest structure)

**Q: What's the difference between v15 and v16?**

A:
- **v15**: Full lattice tracking - maximum accuracy, slower execution
- **v16**: Map-based tracking - validated approximation, faster execution
- Use v15 for validation and detailed studies
- Use v16 for parameter scans and production runs where speed matters

**Q: Why are there so many versions?**

A: Each version represents a development milestone:
- Some are exploratory (v0, v7)
- Some are benchmarks (v8, v10)
- Some are production versions (v14, v15, v16)
- Keep versions to maintain reproducibility and track evolution

**Q: Which versions are still actively used?**

A: As of May 2025:
- **Active**: v13, v14, v15, v16
- **Reference**: v11, v10
- **Archived**: v0-v9, v12

**Q: Can I delete old versions?**

A: Not recommended! Old versions:
- Provide reproducibility for past results
- Show development history
- Serve as references for specific techniques
- Are needed for benchmarking

---

## Common Issues & Solutions

### Issue: "Which version has feature X?"

**Solution**: Check the Feature Matrix in [QUICK_REFERENCE.md](QUICK_REFERENCE.md)

Or use this quick lookup:

```bash
# Search for specific feature across versions
grep -r "feature_name" code/v*/README.md
```

---

### Issue: "I need IBS but my simulations are too slow"

**Options**:
1. **Use v16** - Map-based with validated IBS (~10-100x faster)
2. **Use v5** - Segmented IBS with map (good accuracy, faster)
3. **Use v4** - Simple map IBS (fastest, good for benchmarks)

**Accuracy vs Speed**:
- Highest accuracy: v15 (full lattice)
- Balanced: v5 (segmented map)
- Fastest: v16 (validated map)

---

### Issue: "I need to validate my wakefield implementation"

**Solution**: Use v10
- Contains XWakes vs PyHEADTAIL comparison
- Comprehensive validation notebooks
- Reference benchmarks

**Files to check**:
- `code/v10/analysis.ipynb` - Main analysis
- `code/v10/comp_phd.ipynb` - PyHEADTAIL comparison

---

### Issue: "My IBS results don't match theory"

**Debugging steps**:
1. Check v4 for pure IBS benchmark (wake effects stripped)
2. Compare with v5 segmented IBS results
3. Verify with v6/v8 full lattice IBS
4. Check if map parameters are optimal (see v9)

**Common causes**:
- Map approximation too simple → Try v5 or full lattice
- Wrong optical functions → Check v7 for map optimization
- Improper segmentation → See v5 for n_segments approach

---

### Issue: "I need to run on a cluster but code isn't portable"

**Solution**: Use v3
- Self-contained structure
- All dependencies enclosed
- Easy deployment

**Or**: Copy structure from v11 (clean, modular)

---

### Issue: "I want to add a new collective effect"

**Best approach**:
1. Start from v11 (cleanest code structure)
2. Check v6 for modular collective effects architecture
3. Reference v14 for how multiple effects are combined
4. Use v12 for testing framework

**Development workflow**:
```
v11 (get clean base)
  → Add feature
  → Test with v12 framework
  → Validate against v15/v16
  → Create new version
```

---

### Issue: "Space charge simulation crashes or gives weird results"

**Check**: v13
- Specialized for space charge at 20 GeV injection
- Contains working configuration
- Has validation data

**Common issues**:
- Space charge most important at injection (20 GeV), negligible at top energy
- Need sufficient mesh resolution
- Check `code/v13/notebook_spacecharge.ipynb`

---

### Issue: "Map vs Lattice results don't agree"

**Debugging**:
1. Check v8 - Contains systematic map vs lattice comparison
2. Check v9 - Map parameter optimization
3. Check v7 - Equivalent map research

**Common causes**:
- Map optical functions not optimal
- Missing nonlinear effects in map
- Map assumes constant optics

**Solution**: Either optimize map parameters (v7, v9) or use full lattice (v6, v15)

---

### Issue: "I need chromaticity/amplitude detuning/jitter/damper"

**Solution**: Use v14, v15, or v16
- All have complete physics suite
- Configurable combinations
- Production-ready

**Check shell scripts**:
- `single_track_xsuite1111.sh` - All effects on
- `single_track_xsuite0000.sh` - Only SR
- Customize as needed

---

### Issue: "Code is messy and hard to understand"

**Solution**: Look at v11
- Major refactoring done
- Clean class structure
- Well-organized directories
- Good reference for understanding the codebase

---

### Issue: "I need to create tests for my code"

**Solution**: Use v12 test framework
- Embedded test cases
- Portable validation
- Diagnostic examples

**Structure**:
```
code/v12/
├── embedded_4_salah/    # Example embedded tests
└── pretraitement.ipynb  # Test preprocessing
```

---

## Best Practices

### When starting a new study:

1. **Define requirements**:
   - What physics do I need?
   - What accuracy level?
   - Speed requirements?

2. **Choose base version**:
   - Production: v15/v16
   - Development: v11
   - Specialized: v13 (space charge)

3. **Create new version** (don't modify existing!):
   ```bash
   cp -r code/v16 code/v17
   # Edit v17/README.md with new description
   ```

4. **Document everything**:
   - Update README.md
   - Note what changed from base version
   - Record parameters used

---

### Version Control Best Practices:

**DO**:
- Create new version for significant changes
- Keep all versions in git
- Document each version thoroughly
- Use descriptive commit messages

**DON'T**:
- Modify old versions (create new ones instead)
- Delete versions (even if "obsolete")
- Mix development in production versions
- Skip documentation

---

### Performance Optimization Tips:

**For speed**:
1. Use map instead of lattice (v16 vs v15)
2. Reduce number of particles if acceptable
3. Reduce number of turns
4. Turn off effects you don't need
5. Use GPU if available (`single_track_xsuite_gpu.py`)

**For accuracy**:
1. Use full lattice (v15)
2. Increase particle number
3. Increase turn count
4. Enable all relevant effects
5. Use segmented IBS (v5) for better IBS accuracy

**Balanced approach**:
1. Start with map (v16) for parameter exploration
2. Validate critical points with full lattice (v15)
3. Use appropriate number of particles (~10^4 to 10^6)
4. Check convergence with turn count

---

## Quick Command Reference

### Find versions with specific feature:
```bash
grep -l "feature_name" code/v*/README.md
```

### List all versions chronologically:
```bash
ls -ltr code/v*
```

### Compare two versions:
```bash
diff -r code/v15 code/v16
```

### Find which version introduced a file:
```bash
git log --all --full-history -- "code/*/filename.py"
```

### Search for code pattern across versions:
```bash
grep -r "pattern" code/v*/
```

---

## Understanding Version Relationships

### Linear progression:
v0 → v1 → v2 → v3 (Early exploration and foundation)

### Parallel development branches:
```
v2 ──┬──> v4 ──> v5 ──> v7 ──> v9 (Map development)
      │
      └──> v6 ──> v8 ──> v10 (Full lattice development)
```

### Convergence to production:
```
v9 (map) ─────┐
              ├──> v11 ──> v14 ──┬──> v15 (lattice production)
v10 (lattice) ┘                  │
                                 └──> v16 (map production)
```

### Specialized branches:
```
v11 ──> v12 (testing)
v11 ──> v13 (space charge)
```

---

## Migrating Between Versions

### From v14 to v15 (lattice production):
- Check shell script naming conventions
- Update physics flag configuration
- Review analysis notebooks

### From v15 to v16 (map production):
- Change from lattice to map tracking
- Verify map parameters (from v9 validation)
- Expect ~10-100x speedup
- Validate critical results against v15

### From older versions to v11+ structure:
1. Adopt `_classes/`, `_inputs/`, `_outputs/`, `_log/` structure
2. Separate tracking scripts from utilities
3. Use JSON for parameters
4. Use HDF5 for outputs
5. Add proper README.md

---

## Getting Help

### For specific physics questions:
- **IBS**: Check v4, v5, v9 READMEs
- **Wakefields**: Check v10 README and notebooks
- **Space charge**: Check v13 notebooks
- **Full physics**: Check v14, v15, v16 documentation

### For code structure questions:
- Check v11 (cleanest implementation)
- Check v6 (modular architecture introduction)
- Check individual version READMEs

### For benchmarking:
- **IBS**: v4, v5, v9
- **Wake**: v10
- **Map vs Lattice**: v8
- **Combined**: v11

---

## Version Selection Flowchart

```
What do you need?
│
├─ New simulation?
│  ├─ Research/validation ──> v15
│  └─ Parameter scan ──> v16
│
├─ Understanding code?
│  ├─ Structure ──> v11
│  ├─ IBS ──> v4, v5
│  └─ Wake ──> v10
│
├─ Testing/development?
│  ├─ Clean base ──> v11
│  └─ Test framework ──> v12
│
├─ Specific feature?
│  ├─ Space charge ──> v13
│  ├─ Full physics ──> v14, v15
│  └─ Fast map ──> v16
│
└─ Benchmarking?
   ├─ IBS ──> v4, v5, v9
   ├─ Wake ──> v10
   └─ Map validation ──> v8
```

---

## Common Error Messages

### "Wake function not found"
- Check `_inputs/` directory for wake CSV files
- Verify file paths in parameters
- See v10 for wake file examples

### "Lattice file missing"
- Check `_inputs/` or `../input_data/` for lattice files
- Verify MADX sequence files are present
- See v15/v16 for current lattice files

### "Class import errors"
- Check `_classes/` directory structure
- Verify utilities*.py files are present
- See v11 for clean class structure

### "HDF5 file corrupted"
- May happen if simulation crashed
- Delete and re-run
- Check disk space

### "GPU compilation failed"
- Fall back to CPU version
- Check CUDA/OpenCL installation
- See regular `.py` scripts instead of `*_gpu.py`

---

## Tips for Reproducibility

1. **Always note version number** in results
2. **Save parameter files** with results
3. **Document any modifications** to version code
4. **Use git tags** for important runs
5. **Archive outputs** with version info

Example:
```bash
# Tag important simulation
git tag -a sim_2025_05_07_v15_full_physics -m "Full physics scan with v15"

# Save parameters with results
cp _inputs/parameters.json _outputs/parameters_used.json
```

---

## Additional Resources

- Main summary: [README.md](README.md)
- Quick lookup: [QUICK_REFERENCE.md](QUICK_REFERENCE.md)
- Individual version READMEs: `code/vX/README.md`

---

*Last updated: December 9, 2025*
