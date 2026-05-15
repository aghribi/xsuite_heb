# XSuite HEB - Single-bunch instability studies for FCC-ee HEB using xsuite

## Overview
This repository contains xsuite-based tracking and analysis tools for studying single-bunch instabilities in the FCC-ee High Energy Booster (HEB). It complements the PyHEADTAIL studies in the parallel pyhdt_heb repository.

## Current Version

**Active branch: `v19`** — Longitudinal jitter and filamentation at injection energy (20 GeV, Z mode, 60,000 turns)

| Branch | Focus                                              | Turns       | Ramp |
|--------|----------------------------------------------------|-------------|------|
| v17    | MPI parallelization, chunked tracking              | ~2,200      | No   |
| v18    | Experiment manager, checkpointing, energy ramp     | ~12,000     | Yes  |
| v19    | Longitudinal jitter, filamentation analysis        | **60,000**  | No   |

## Repository Structure

Each version lives on its own git branch. The active branch (`v19`) contains only the current version's code.

```
xsuite_heb/                  (branch: v19)
├── code/
│   └── v19/                 # Longitudinal jitter + filamentation [CURRENT]
│       ├── _classes/        # utilities60.py, experiment_manager.py
│       ├── _inputs/         # Booster params, lattice JSON, wake CSV
│       ├── analysis/        # analysis_01.ipynb, analysis_filamentation.ipynb
│       ├── logs/
│       ├── run_simulation.py
│       ├── submit_single.sh
│       ├── submit_test.sh
│       └── test_v19.py
├── input_data/              # Shared raw input data (lattice, impedance files)
│   ├── impedances_30mm/
│   └── optics/
├── conda_list_xsuite.yml
└── XS.yml
```

Previous versions are preserved on their own branches (`v17`, `v18`, etc.) and are not duplicated here.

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
1. Configure simulation parameters in `code/v19/_inputs/`
2. Submit a job using the v19 scripts:
```bash
cd code/v19
sbatch submit_single.sh
# or with custom parameters:
sbatch --export=ALL,WAKE=1,IBS=1,JITTER=1,JITTER_AMPLITUDE=1.0 submit_single.sh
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
- Current version: v19 (branch `v19`)
- See `code/v19/README.md` for detailed plan, todo list, and folder organisation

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