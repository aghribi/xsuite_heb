# Development Timeline - FCC-ee HEB Xsuite Versions

Visual representation of the project evolution from 2023 to 2025

---

## Chronological Timeline

```
2023-2024          July 2024         Aug-Dec 2024       Sep 2024
    │                  │                   │                │
    v0                 v1                  v2               v3, v4
    │                  │                   │                │
Exploration      Reference Fork      Foundation       Portability
 (Playground)    (Ali's work)        (Core IBS,      & IBS Maps
                                    Wake, SR, Data
                                     Management)


Sep 18, 2024     Nov 11, 2024      Nov 19, 2024      Jan 2025
    │                 │                 │                │
    v5                v6                v7               v8
    │                 │                 │                │
 Segmented        Full Lattice      Map Studies    Map vs Lattice
IBS (n_seg)       Tracking          Research        Benchmark
Innovation                                          + XWakes


Jan-Feb 2025     Feb 4, 2025      Mar 25, 2025     Apr 10, 2025
    │                │                 │                │
    v9               v10               v11, v13         v12
    │                │                 │                │
 Map with IBS    XWakes vs         Refactor       Test Framework
 Validation      PyHEADTAIL        + Space        Development
                 Comparison         Charge


Mar 25, 2025+        May 7, 2025             May 7, 2025
    │                     │                       │
    v14                   v15                     v16
    │                     │                       │
Production Base      Lattice Prod           Map Production
(Full Physics)       (Systematic)           (Optimized)
```

---

## Development Phases

### Phase 1: Foundation (2023 - December 2024)
**Duration**: ~18 months
**Goal**: Establish basic tracking capabilities

```
Timeline:
├── 2023-2024: v0 - Initial exploration
│   └── xsuite playground, early testing
│
├── July 2024: v1 - Reference implementation
│   └── Fork from Ali's work
│
├── Aug-Dec 2024: v2 - Core foundation ⭐ MAJOR MILESTONE
│   ├── IBS implementation
│   ├── Wakefield implementation
│   ├── Synchrotron radiation
│   └── Data management system
│
├── Sep 2024: v3 - Portability
│   └── Self-contained tracking system
│
└── Sep 2024: v4 - IBS benchmarking
    └── LineSegmentMap from twiss
```

**Key Achievement**: Working collective effects simulation with IBS, wakefields, and SR

---

### Phase 2: Map Development (Sep - Nov 2024)
**Duration**: 3 months
**Goal**: Optimize computational efficiency

```
Timeline:
├── Sep 18, 2024: v5 - Segmented IBS ⭐ INNOVATION
│   └── n_segments for continuous IBS representation
│
├── Nov 11, 2024: v6 - Full Lattice ⭐ PARADIGM SHIFT
│   ├── Complete lattice tracking
│   └── Modular collective effects
│
└── Nov 19, 2024: v7 - Map Research
    └── Systematic study of equivalent maps
```

**Key Achievement**: Two parallel approaches established (map vs lattice)

---

### Phase 3: Validation & Benchmarking (Jan - Apr 2025)
**Duration**: 4 months
**Goal**: Validate and compare implementations

```
Timeline:
├── Jan 2025: v8 - Map vs Lattice Comparison
│   ├── Systematic benchmarking
│   └── XWakes integration ⭐
│
├── Jan-Feb 2025: v9 - Map Validation
│   └── Linear map with IBS optimization
│
├── Feb 4, 2025: v10 - Wakefield Benchmark ⭐ MAJOR VALIDATION
│   └── XWakes vs PyHEADTAIL comparison
│
├── Mar 25, 2025: v11 - Code Refactoring
│   └── Clean, maintainable structure
│
├── Mar-May 2025: v13 - Space Charge
│   └── SC at 20 GeV injection (inputs from Antoine)
│
└── Apr 10, 2025: v12 - Test Framework
    └── Embedded diagnostic tests
```

**Key Achievement**: Validated implementations with comprehensive benchmarks

---

### Phase 4: Production (Mar - May 2025)
**Duration**: 2+ months
**Goal**: Production-ready implementations

```
Timeline:
├── Mar 25, 2025+: v14 - Production Base ⭐ MAJOR MILESTONE
│   ├── Chromaticity
│   ├── Amplitude detuning
│   ├── Jitter
│   └── Transverse damper
│   └── All effects except SC and ramp integrated
│
├── May 7, 2025: v15 - Lattice Production ⭐ CURRENT PRODUCTION
│   ├── Full lattice tracking
│   ├── Systematic physics combinations
│   └── Maximum accuracy
│
└── May 7, 2025: v16 - Map Production ⭐ CURRENT PRODUCTION
    ├── Validated map-based tracking
    ├── Optimized efficiency
    └── Same physics as v15
```

**Key Achievement**: Production-ready with complete physics suite

---

## Feature Introduction Timeline

```
Feature                     │ 2023 │ 2024 │ Jan │ Feb │ Mar │ Apr │ May │
                           │      │      │ 2025│ 2025│ 2025│ 2025│ 2025│
───────────────────────────┼──────┼──────┼─────┼─────┼─────┼─────┼─────┤
Synchrotron Radiation      │      │  v2  │     │     │     │     │     │
IBS (Basic)                │      │  v2  │     │     │     │     │     │
Wakefields (CSV)           │      │  v2  │     │     │     │     │     │
LineSegmentMap             │      │  v4  │     │     │     │     │     │
Segmented IBS              │      │  v5  │     │     │     │     │     │
Full Lattice Tracking      │      │  v6  │     │     │     │     │     │
XWakes                     │      │      │ v8  │     │     │     │     │
Map Optimization           │      │  v7  │ v9  │     │     │     │     │
PyHEADTAIL Comparison      │      │      │     │ v10 │     │     │     │
Space Charge               │      │      │     │     │ v13 │     │     │
Chromaticity               │      │      │     │     │ v14 │     │     │
Amplitude Detuning         │      │      │     │     │ v14 │     │     │
Jitter                     │      │      │     │     │ v14 │     │     │
Transverse Damper          │      │      │     │     │ v14 │     │     │
Production Suite           │      │      │     │     │     │     │ v15 │
                           │      │      │     │     │     │     │ v16 │
```

---

## Major Milestones

### 🎯 Milestone 1: Core Implementation (v2, Aug-Dec 2024)
**Why important**: First working version with all basic collective effects
**Impact**: Foundation for all subsequent development

### 🎯 Milestone 2: Dual-Path Approach (v5-v6, Sep-Nov 2024)
**Why important**: Established both map and lattice approaches
**Impact**: Flexibility in accuracy vs speed tradeoffs

### 🎯 Milestone 3: XWakes Integration (v8, Jan 2025)
**Why important**: Modern, maintainable wakefield implementation
**Impact**: Better integration with xsuite ecosystem

### 🎯 Milestone 4: Comprehensive Validation (v10, Feb 2025)
**Why important**: Validated against external code (PyHEADTAIL)
**Impact**: Confidence in results

### 🎯 Milestone 5: Complete Physics (v14, Mar 2025)
**Why important**: All planned effects (except SC and ramp) integrated
**Impact**: Ready for realistic simulations

### 🎯 Milestone 6: Production Ready (v15-v16, May 2025)
**Why important**: Systematic production implementations
**Impact**: Ready for physics studies and publications

---

## Version Categories Over Time

```
                    RESEARCH & DEVELOPMENT
                    ──────────────────────
Exploration:        v0 ────────────────────────────────────>
Reference:          v1 ────>
Foundation:              v2 ──────>
Portability:                  v3 ────>
IBS Focus:                       v4 ──> v5 ──────>
Map Studies:                              v7 ──> v9 ────>
Lattice Focus:                         v6 ──────> v8 ────>
Validation:                                    v8,v9,v10 ──>
Testing:                                              v12 ──>

                    PRODUCTION VERSIONS
                    ──────────────────
Refactored:                                       v11 ────>
Specialized:                                         v13 ──>
Production Base:                                       v14 ──>
Production Use:                                           v15,v16 ──>
```

---

## Branching and Merging Visualization

```
                      Exploration Phase
                            │
                            v0 (2023-2024)
                            │
                            v1 (Jul 2024)
                            │
                    Foundation & Core Dev
                            │
                            v2 (Aug-Dec 2024)
                            │
                            ├───────────────────┐
                            │                   │
                    Map Development      Full Lattice Dev
                            │                   │
                    v3 ──> v4 ──> v5           v6
                            │                   │
                            v7                  │
                            │                   │
                    v9 (Map validation)        v8 (XWakes)
                            │                   │
                            └────────┬──────────┘
                                     │
                            Convergence & Validation
                                     │
                                    v10 (Wake benchmark)
                                     │
                                    v11 (Refactor)
                                     │
                         ┌───────────┼────────────┐
                         │           │            │
                        v12       v13 (SC)       v14 (Full Physics)
                      (Tests)                     │
                                          ┌───────┴────────┐
                                          │                │
                                    v15 (Lattice)    v16 (Map)

                                    CURRENT PRODUCTION
```

---

## Development Velocity

```
Versions per Month:

2023  │ ▓ (v0 development)
2024  │
  Jan │
  Feb │
  Mar │
  Apr │
  May │
  Jun │
  Jul │ █ (v1)
  Aug │ ████ (v2)
  Sep │ ██ (v2, v3, v4)
  Oct │ ██ (v2, v4)
  Nov │ ██ (v2, v5, v6, v7)
  Dec │ █ (v2)

2025  │
  Jan │ ███ (v8, v9)
  Feb │ ██ (v9, v10)
  Mar │ ████ (v11, v13, v14)
  Apr │ █ (v12)
  May │ ███ (v13, v14, v15, v16)

Peak Development: March-May 2025 (production push)
Steady Development: Aug 2024 - Feb 2025 (foundation & validation)
```

---

## Code Maturity Evolution

```
Code Quality Trend:

Low  │
     │  v0
     │   ╲
     │    v1
     │     ╲
Med  │      v2──v3
     │         ╲  ╲
     │          v4─v5──v7
     │            ╲  ╲  ╲
High │             v6──v8──v9──v10
     │                          ╲  ╲
     │                           ╲  ╲
Very │                            v11──v12
High │                              ╲  ╱
     │                               v14
Prod │                                 ╲
     │                                  v15──v16
     │
     └────────────────────────────────────────────────────────>
      2023    2024         2024-2025         2025      Time
```

---

## Feature Coverage Over Time

```
Number of Physics Features:

14 │                                              ┌─ v14,v15,v16
12 │                                              │  (Full Suite)
10 │                                         ┌────┘
 8 │                                    ┌────┤ v13 (SC)
 6 │              ┌────────────────────┤
 4 │         ┌────┤ v2,v6,v8,v10       │
 2 │    ┌────┤    (Core effects)       │
 0 │────┤ v0,v1                         │
   └────┴────┴────┴────┴────┴────┴────┴────┴────>
      2023  2024            2025          Time

Features:
1. SR, 2. IBS, 3. Wake, 4. XWakes, 5. Map, 6. Lattice,
7. Segmented IBS, 8. Space Charge, 9. Chromaticity,
10. Amp Detuning, 11. Jitter, 12. Damper, 13. GPU, 14. Modular
```

---

## Current Status (December 2025)

### Active Development:
- **v15**: Production lattice tracking
- **v16**: Production map tracking
- **v14**: Production base (ongoing refinements)
- **v13**: Space charge studies

### Reference Versions:
- **v11**: Code reference (cleanest structure)
- **v10**: Wakefield validation
- **v8**: Map vs lattice comparison

### Archived (Complete):
- **v0-v7, v9, v12**: Development and research versions
  - Kept for reproducibility and historical reference
  - Not recommended for new work

---

## Looking Forward

### Potential Future Versions:

**v17-v18**: Possible future developments
- Ramp simulation integration
- Combined space charge + all effects
- Machine learning integration
- Advanced GPU optimizations
- Multi-bunch effects

**vX_special**: Specialized studies
- Long-term simulations
- Specific lattice configurations
- Beam-beam effects
- Impedance studies

---

## Statistics

**Total Versions**: 17 (v0-v16 + v4_bis)
**Active Versions**: 4 (v13, v14, v15, v16)
**Development Duration**: ~2 years (2023-2025)
**Major Milestones**: 6
**Feature Count**: 14+ physics features and capabilities

---

## Timeline Legend

- ⭐ Major Milestone
- 📊 Benchmarking Version
- 🔧 Development/Research Version
- 🚀 Production Version
- 🧪 Testing/Validation Version

---

*Last updated: December 9, 2025*
