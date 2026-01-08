# Energy Ramp Implementation Guide for Xsuite

## Overview
This guide explains how to implement energy ramping in Xsuite based on the official documentation and examples.

## Key Concepts

### 1. EnergyProgram Object
The `xt.EnergyProgram` is the core object for time-dependent energy evolution:
```python
energy_program = xt.EnergyProgram(
    t_s=time_array,              # Time points in seconds
    kinetic_energy0=E_kin_array  # Kinetic energy in eV
)
```

**Important**: Use **kinetic energy**, not total energy!

### 2. Attaching to Line
```python
line.energy_program = energy_program
```

### 3. RF Frequency Synchronization
RF cavities must track the changing revolution frequency:
```python
# Calculate RF frequency evolution
h_rf = harmonic_number
f_rev_ramp = energy_program.get_frev_at_t_s(t_s)
f_rf_ramp = h_rf * f_rev_ramp

# Create time-dependent function
line.functions['fun_f_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=f_rf_ramp)

# Link cavity frequency
line['cavity_name'].frequency = line.functions['fun_f_rf'](line.ref['t_turn_s'])
```

### 4. Enable Time-Dependent Tracking
**CRITICAL**: Must enable before tracking!
```python
line.enable_time_dependent_vars = True
line['t_turn_s'] = 0.0  # Set initial time
line.track(particles, num_turns=N, turn_by_turn_monitor=True)
```

## Your Energy Ramp Data Structure

The pickle file `ramp_Z_overshoot_no_wigglers.pickle` contains:

```
ramp_data/
├── time/                    # 180 time points
│   ├── time_ramp_s         # Time array [s]
│   ├── energy_ramp_eV      # Total energy [eV]
│   ├── voltage_ramp_V      # RF voltage [V]
│   ├── phi_s               # Synchronous phase [rad]
│   ├── revolution_frequency # f_rev [Hz]
│   └── ... (emittances, energy spread, etc.)
└── turn/                    # 2443 turns
    ├── turn_ramp           # Turn numbers
    ├── time_ramp_s         # Time per turn [s]
    ├── energy_ramp_eV      # Total energy per turn [eV]
    └── ... (same parameters as time/)
```

### Ramp Characteristics
- **Duration**: ~738 ms (2443 turns)
- **Energy range**: 20 GeV → 51.55 GeV (total energy)
- **Kinetic energy**: 19.489 GeV → 51.039 GeV
- **Revolution frequency**: 3.307 kHz (constant)
- **Particle**: Electrons (mass = 0.511 MeV/c²)

## Implementation Checklist

- [ ] Load ramp data from pickle file
- [ ] Extract `time_ramp_s` and `energy_ramp_eV`
- [ ] Convert total energy to kinetic energy: `E_kin = E_total - m_e_c²`
- [ ] Create `xt.EnergyProgram(t_s, kinetic_energy0)`
- [ ] Attach to line: `line.energy_program = ...`
- [ ] Find RF cavities: `line.get_elements_of_type(xt.Cavity)`
- [ ] Calculate harmonic number: `h = f_RF / f_rev`
- [ ] Create RF frequency function
- [ ] Link cavity frequency to function
- [ ] Build tracker: `line.build_tracker()`
- [ ] Enable time-dependent vars: `line.enable_time_dependent_vars = True`
- [ ] Set initial time: `line['t_turn_s'] = 0.0`
- [ ] Track with monitoring: `line.track(..., turn_by_turn_monitor=True)`

## Common Pitfalls

1. **Using total energy instead of kinetic energy**
   - Solution: `E_kin = E_total - mass0`

2. **Forgetting to enable time-dependent variables**
   - Solution: `line.enable_time_dependent_vars = True`

3. **Not synchronizing RF frequency**
   - Result: Particles drift out of RF bucket
   - Solution: Link cavity frequency to `get_frev_at_t_s()`

4. **Wrong time initialization**
   - Solution: Explicitly set `line['t_turn_s'] = 0.0` before tracking

5. **Mismatched reference particle**
   - Ensure particle p0c matches first energy point in ramp

## Energy Program API

### Query Methods
```python
# Get energy at specific time
E_kin = line.energy_program.get_kinetic_energy0_at_t_s(t)

# Get revolution frequency at specific time
f_rev = line.energy_program.get_frev_at_t_s(t)

# Current values (based on line['t_turn_s'])
line.particle_ref.kinetic_energy0
line.particle_ref.p0c
```

### Automatic Updates
When `enable_time_dependent_vars = True`:
- `t_turn_s` increments automatically each turn
- Reference particle energy updates from energy program
- RF frequency updates from linked function
- All energy-dependent parameters update accordingly

## Transverse Dynamics Considerations

During acceleration, transverse beam size evolves:
```
σ_x,y ∝ √(β_x,y * ε_x,y / (γ * β_rel))
```

Where:
- `β_x,y`: Betatron function
- `ε_x,y`: Emittance (geometric)
- `γ, β_rel`: Relativistic factors

For constant normalized emittance:
- Geometric emittance decreases: `ε ∝ 1/γ`
- Beam size decreases (adiabatic damping)

### Optics Matching
If energy range is large, may need to:
1. Adjust quadrupole strengths during ramp
2. Avoid crossing resonances
3. Maintain desired tunes

Example:
```python
opt = line.match(
    method='4d',
    vary=[xt.Vary('quad_k1', step=1e-4)],
    targets=[xt.Target('qx', value=4.15, tol=1e-5)]
)
opt.solve()
```

## Example: Load and Apply Ramp

```python
import pickle
import xtrack as xt
import numpy as np

# 1. Load ramp
with open('ramp_Z_overshoot_no_wigglers.pickle', 'rb') as f:
    ramp_data = pickle.load(f)

# 2. Extract data
t_s = ramp_data['time']['time_ramp_s']
E_total_eV = ramp_data['time']['energy_ramp_eV']
m_e_eV = 0.51099895e6
E_kin_eV = E_total_eV - m_e_eV

# 3. Load line
line = xt.Line.from_json('heb_ring_withcav.json')

# 4. Create and attach energy program
line.energy_program = xt.EnergyProgram(t_s=t_s, kinetic_energy0=E_kin_eV)

# 5. Configure RF
cavities = line.get_elements_of_type(xt.Cavity)
cavity_name = cavities[0][0]
f_rf_initial = line[cavity_name].frequency
f_rev = ramp_data['time']['revolution_frequency']
h_rf = int(np.round(f_rf_initial / f_rev))

f_rev_ramp = line.energy_program.get_frev_at_t_s(t_s)
line.functions['fun_f_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=h_rf*f_rev_ramp)
line[cavity_name].frequency = line.functions['fun_f_rf'](line.ref['t_turn_s'])

# 6. Track
line.build_tracker()
line.enable_time_dependent_vars = True
line['t_turn_s'] = 0.0

particles = xt.Particles(p0c=np.sqrt(E_total_eV[0]**2 - m_e_eV**2), ...)
line.track(particles, num_turns=2443, turn_by_turn_monitor=True)
```

## References

- [Xsuite User Guide - Acceleration](https://xsuite.readthedocs.io/en/latest/track.html#acceleration)
- [Xtrack Acceleration Examples](https://github.com/xsuite/xtrack/tree/main/examples/acceleration)
  - `000_acceleration.py`: Basic acceleration concepts
  - `001_energy_ramp.py`: Energy program implementation
  - `002_energy_ramp_transverse.py`: Transverse dynamics with ramping

## Next Steps

1. **Run the exploration notebook**: `explore_energy_ramp.ipynb`
2. **Validate tracking**: Compare results with ramp data expectations
3. **Add collective effects**: Space charge, impedance, radiation
4. **Full ramp tracking**: All 2443 turns
5. **Instability analysis**: Monitor growth rates during acceleration
