# CellPredict

ML-Augmented Multiphysics Failure Mode Simulation Pipeline for Single-Cell Li-ion Batteries.

## Overview

CellPredict simulates the electrochemical, thermal, and mechanical behavior of a single 18650 lithium-ion cell under normal operation and abuse conditions, and trains neural surrogates to enable real-time inference.

**Phase 1A (MVP)** targets:
- Chemistry: **LFP**
- Scenarios: Normal cycling, Oven test
- Coupling: One-way file handoffs (PyBaMM → OpenFOAM → MOOSE)
- Surrogates: NN-EChem + reduced NN-Thermal

**Phase 1B** will add preCICE two-way coupling, extended abuse scenarios, and full 3D surrogate suites.

## Quick Start

### Prerequisites
- Python 3.11+
- [uv](https://docs.astral.sh/uv/)
- [Docker](https://www.docker.com/)

### Setup

```bash
# Clone and enter repository
cd /Volumes/Dev/CellPredict

# Run automated setup (builds Docker images, creates data dirs)
./scripts/setup_env.sh

# Install Python dependencies
uv sync --extra dev

# Activate virtual environment
source .venv/bin/activate
```

### Run Individual Components

```bash
# Electrochemistry (PyBaMM LFP model)
python scripts/run_electrochem.py --scenario normal_cycling --c-rate 1.0

# Geometry & meshing
python scripts/run_meshing.py --resolution medium

# Thermal (OpenFOAM)
python scripts/run_thermal.py --scenario oven_test --ambient-temp 150

# Mechanical (MOOSE)
python scripts/run_mechanics.py --scenario oven_test

# Full pipeline
python scripts/run_pipeline.py --scenario oven_test --config configs/oven_test.yaml
```

## Project Structure

```
cellpredict/
├── src/cellpredict/        # Core Python package
│   ├── electrochem/        # PyBaMM wrappers
│   ├── thermal/            # OpenFOAM case templates
│   ├── mechanics/          # MOOSE input generators
│   ├── geometry/           # Gmsh scripted meshing
│   ├── coupling/           # Pipeline orchestrator
│   ├── ml/                 # Surrogates & inference API
│   └── utils/              # HDF5 schema, config, logging
├── docker/                 # Container definitions
│   ├── openfoam-cht/
│   ├── moose-mechanical/
│   ├── gmsh-mesher/
│   └── precice-coupler/
├── cases/                  # Scenario configurations
├── data/                   # Raw & processed datasets
├── notebooks/              # Exploration & validation
├── scripts/                # Runner scripts
└── tests/                  # Test suite
```

## Tool Stack

| Domain | Tool | Delivery |
|--------|------|----------|
| Electrochemistry | PyBaMM | Python (uv) |
| 3D Thermal-Fluid | OpenFOAM | Docker |
| Solid Mechanics | MOOSE | Docker |
| Coupling | preCICE | Docker (Phase 1B) |
| Geometry/Mesh | Gmsh | Docker |
| ML Surrogates | PyTorch | Python (uv) |
| Visualization | ParaView | Docker |

## License

MIT
