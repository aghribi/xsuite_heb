# XSuite HEB - Single-bunch instability studies for FCC-ee HEB using xsuite

## Overview
This repository contains xsuite-based tracking and analysis tools for studying single-bunch instabilities in the FCC-ee High Energy Booster (HEB). It complements the PyHEADTAIL studies in the parallel pyhdt_heb repository.

## Repository Structure

```
xsuite_heb/
├── code/                     # Main simulation code
│   ├── v0/ - v13/           # Version-controlled implementations
│   ├── test_script/         # Test cases and validation scripts  
│   ├── wakes_examples/      # Example wake function implementations
│   └── presentation_CEI/    # Analysis results & presentations
├── input_data/              # Input data files
│   ├── impedances_30mm/     # Impedance tables for 30mm pipe
│   ├── optics/             # Lattice/optics files
│   └── *.json              # Machine & beam parameters
└── results/                # Simulation outputs
    ├── results_bench/      # Benchmark results
    ├── results_criann/     # HPC cluster results 
    └── results_local/      # Local test results
```

## Key Features
- Full xsuite-based beam tracking with impedance effects
- Modular architecture with version-controlled implementations
- Comprehensive parameter scan capabilities
- HPC-ready with cluster submission scripts
- Analysis tools and visualization notebooks

## Getting Started

### Prerequisites
Required Python packages are specified in:
- `conda_list_xsuite.yml` - Full conda environment
- `XS.yml` - Core xsuite dependencies

### Installation
```bash
# Create conda environment
conda env create -f conda_list_xsuite.yml

# Activate environment
conda activate xsuite_env
```

### Basic Usage
1. Configure simulation parameters in input JSON files under `input_data/`
2. Choose appropriate driver script from latest version (v13)
3. Run simulation:
```bash
python code/v13/main_tracking.py --input input_data/_inj90_.json
```

## Input Data
- Machine parameters: `Booster_parameter_table.json`
- Injection scenarios:
  - `_inj90_.json`
  - `_inj60_.json`
- Wake/impedance data:
  - `heb_wake_round_cu_30.0mm.csv`
  - Additional tables in `impedances_30mm/`

## Results Structure
- `results_local/`: Development and testing outputs
- `results_bench/`: Benchmark cases and validation results 
- `results_criann/`: Large-scale parameter scans on HPC
- Analysis scripts in `code/analysis/`
- Tune shift data: `results/tune_shift_data.txt`

## Development & Testing
- Current version: v13
- Test scripts in `code/test_script/`
- Example wake implementations: `code/wakes_examples/`
- Lattice validation: `code/xsuite-lattice-vs-segment-map-investigation/`

## HPC Usage
Results directories for different compute resources:
- Local: `results_local/`
- Benchmark cluster: `results_bench/`
- CRIANN cluster: `results_criann/`

## Contributing
- Use version-controlled directories (`v*/`) for new implementations
- Add tests to `test_script/`
- Document changes in version-specific READMEs

## Related Projects
- PyHEADTAIL implementation: pyhdt_heb
- Common input data formats shared between implementations
- Complementary analysis tools and notebooks

## Authors & Contact
For technical questions, use the project issue tracker or contact information in the repository metadata.

## License
Refer to repository license file. If not present, assume proprietary code.

## Further Reading
- Implementation notes: `code/README.md`
- Version changelogs in respective `v*/README.md` files
- Presentation materials: `code/presentation_CEI/`