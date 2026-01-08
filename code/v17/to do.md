to do
- [ ] `OSError: Unable to create file (unable to truncate a file which is already open)` Remember to automatically delete the resulting h5 file if it has not been completely written.
- [ ] check if line is frozen and discard tracker if needed before appending elements
rebuild tracker after appending elements
- [ ] manage radiation model when adding IBS element
=> if radiation model is quantumd, isable quantum excitation when IBS is enabled, and re-enable it after adding IBS element
- robustness check when adding elements (IBS, damper, wakefield) to avoid adding multiple times the same element
- [ ] improve logging messages
- [ ] improve documentation
- [ ] adadapt inputs/outputs to openPMD format - comes later
- [ ] set-up tests : every time a change is made to the code, run a set of tests to make sure nothing is broken. This run shdould be automated and use every single combination of options (wake on/off, ibs on/off, damper on/off, jitter on/off, dispersion on/off, origin = map/lattice, kernel = cpu/gpu/omp, ...)
- add enegy ramp model based on `explore_energy_ramp.ipynb`