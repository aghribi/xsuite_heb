### Date of creation
2025 Feb. 4th

### Author
Adnan Ghribi

### Summary
This folder is dedicated to benchmarking map vs lattice with wakefield and without IBS

# Content
see content.md

# Usage
`python map_xw_ibs.py ibs wake`
- ibs = 1 -> ibs active
- ibs = 0 -> ibs not active
- wake = 0 -> wake not active
- wake = 1 -> wake active through xwakes
- wake = 2 -> wake active through pyheadtail in xsuite (transverse + longitudinal in one file)
- wake = 3 -> wake active through pyheadtail in xsuite (transverse + longitudinal in two files)

# Done
- [x] IBS equivalent line segment map => agreement
- [x] XSuite vs PyHEADTAIL (pure) benchmark => agreement
- [x] XSuite vs PyHEADTAIL (in xsuite) benchmark => longitudinal emittance difference

# To do
- [ ] IBS wake interplay (without amplitude detuning, chromaticity, jitter etc ...)
- [ ] Add clean code
- [ ] Add clean outputs with momenta and metadata
- [ ] Np = 2.4e10 --> Np = 2.7e10 particles for the z mode baseline scenario
- [ ] Add chromaticity
- [ ] Add amplitude detuning
- [ ] Add jitter
- [ ] Add transverse damper
- [ ] Add space charge (@20GeV)
- [ ] Add ramp (in agreement with the ramp strategy)