# CellPredict: A Multi-Physics Simulation Framework for Lithium-Ion Cell Failure Prediction

**Concept Note — April 2026**

---

## Abstract

CellPredict is an open-source simulation framework that couples electrochemistry, thermal transport, and solid mechanics to predict the onset of failure in cylindrical lithium-ion cells. The architecture chains three established open-source solvers — **PyBaMM** for battery electrochemistry, **OpenFOAM** for conjugate heat transfer, and **MOOSE** for thermo-mechanical stress analysis — into a single automated pipeline. Results are stored in a unified HDF5 schema, enabling downstream training of neural surrogate models for real-time inference. This note presents the Phase 1A implementation (one-way coupling, homogeneous jellyroll) together with validation results for an LFP 18650 cell under normal cycling and oven-test conditions.

---

## 1. Motivation

Lithium-ion cell failure is a multi-scale, multi-physics problem. Abuse scenarios — overcharge, external short, or thermal runaway — involve coupled processes:

- **Electrochemical:** SEI decomposition, gas generation, intercalation-induced stress
- **Thermal:** Heat generation from ohmic, entropic, and reaction sources; non-uniform temperature fields
- **Mechanical:** Thermal expansion and internal gas pressure cause can bulging; vent disk rupture precedes catastrophic failure

Current practice relies on expensive experimental campaigns (ARC calorimetry, DIC bulging measurements) or isolated single-physics models. CellPredict bridges this gap by providing a **reproducible, containerised simulation pipeline** that captures the essential couplings at engineering-relevant fidelity.

---

## 2. Technical Approach

### 2.1 Architecture Overview

The pipeline follows a three-stage, one-way coupling strategy (Phase 1A):

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  PyBaMM     │───→│  OpenFOAM   │───→│   MOOSE     │
│Electrochem  │    │   Thermal   │    │  Mechanics  │
└─────────────┘    └─────────────┘    └─────────────┘
      │                   │                   │
   ec.h5             thermal.h5         mechanical.h5
```

**Data flow:**
1. **PyBaMM** computes voltage, current, and volumetric heat generation $Q_{\text{gen}}(t)$ using the SPMe model with lumped thermal feedback.
2. **OpenFOAM** solves the transient heat equation with $Q_{\text{gen}}$ as a uniform source term, producing a time-dependent temperature field $T(\mathbf{x}, t)$.
3. **MOOSE** performs a quasi-static thermo-mechanical analysis: the can is heated according to the peak surface temperature from OpenFOAM and loaded by internal gas pressure, yielding stress fields and radial displacement.

All outputs conform to a single **HDF5 schema** (`time`, `voltage`, `current`, `temperature_avg`, `heat_generation` trajectories + scalar metadata), enabling direct ingestion by PyTorch training loops.

### 2.2 Software Stack

| Layer | Tool | Purpose | Container |
|-------|------|---------|-----------|
| Electrochemistry | PyBaMM 24.x | SPMe/DFN with thermal | Native (Python) |
| Geometry | Gmsh 4.x | Parametric 18650 mesh | Native (Python) |
| Thermal | OpenFOAM v11 | `laplacianFoam` + source | `cellpredict-openfoam` |
| Mechanics | MOOSE (INL) | `StressDivergenceTensors` | `cellpredict-moose` |
| ML Surrogate | PyTorch | FNO / U-Net regression | Native (Python) |

The entire pipeline is orchestrated by a Python `SimulationPipeline` class with scenario-based configuration (normal cycling, oven test, overcharge).

---

## 3. Electrochemistry Module

### 3.1 Model Formulation

We use the **Single Particle Model with electrolyte (SPMe)** as the baseline electrochemical solver. For an LFP 18650 cell, the **Prada2013** parameter set provides the core LFP thermodynamics, while geometric and thermal parameters are merged from **Chen2020** to complete the cell description:

- Nominal capacity: 1.1 Ah
- Dimensions: $\phi$18 mm $\times$ 65 mm
- Operating window: 2.0 – 3.65 V

The lumped thermal model solves:

$$
\rho C_p \frac{d\bar{T}}{dt} = \bar{Q}_{\text{gen}} - \frac{h A}{V}(\bar{T} - T_\infty)
$$

where $\bar{Q}_{\text{gen}}$ is the volume-averaged heat generation from ohmic, entropic, and reaction sources.

### 3.2 Validation — Discharge Curves

**Figure 1** compares simulated discharge curves at 0.5C, 1.0C, and 2.0C against expected LFP behaviour. The flat plateau at ~3.2 V and the characteristic voltage relaxation at end-of-discharge are captured correctly.

![LFP Discharge Curves](figures/01_discharge_curves.png)
*Figure 1: (Left) Voltage vs discharged capacity for 0.5C, 1.0C and 2.0C at 25 °C ambient. (Right) Corresponding cell temperature rise showing higher C-rates produce proportionally more heat.*

### 3.3 Validation — Oven Test

**Figure 2** shows the lumped thermal response when the cell is placed in ovens at 100 °C, 150 °C, and 200 °C. The model captures the exponential approach to equilibrium governed by the Biot number and heat transfer coefficient.

![Oven Test](figures/02_oven_test.png)
*Figure 2: Cell temperature evolution during oven exposure. Higher setpoints drive faster heating; the lumped model captures the characteristic time constant of the can–jellyroll assembly.*

### 3.4 Heat Generation Characterisation

**Figure 3** displays the 1C charge/discharge current profile and the corresponding volumetric heat generation. Peaks coincide with the C/1 transitions where overpotentials are largest.

![Heat Generation](figures/03_heat_generation.png)
*Figure 3: (Top) Applied current profile for a full charge–discharge cycle at 1C. (Bottom) Volumetric heat generation $Q_{\text{gen}}$ showing peaks at current transitions due to activation and ohmic losses.*

### 3.5 Rate Capability

**Figure 4** summarises the maximum temperature rise as a function of C-rate. The relationship is approximately linear up to 1.5C, beyond which solver convergence degrades — a known limitation of the SPMe at high rates.

![Temp vs C-rate](figures/04_temp_vs_crate.png)
*Figure 4: Maximum cell temperature vs discharge C-rate (0.2C – 1.5C). The linear trend confirms that ohmic heating dominates in this regime.*

---

## 4. Thermal Module (OpenFOAM)

### 4.1 Model Formulation

The thermal module translates the volume-averaged heat generation from PyBaMM into a spatially resolved CFD simulation. For Phase 1A, the jellyroll and can are modelled as a **homogeneous domain** with effective thermal properties:

- Thermal diffusivity: $\alpha = 1.0 \times 10^{-6}$ m²/s
- Boundary conditions:
  - **Symmetry plane** ($r = 0$): zero heat flux
  - **Can surface** ($r = R$): fixed temperature $T_\infty = 298.15$ K
  - **Top/bottom**: zero gradient

The solver is `laplacianFoam` from OpenFOAM v11, solving:

$$
\frac{\partial T}{\partial t} = \alpha \nabla^2 T + \frac{Q_{\text{gen}}}{\rho C_p}
$$

with a `semiImplicitSource` fvModel injecting the uniform source term $Q_{\text{gen}}/(\rho C_p)$.

### 4.2 Results — Temperature Field

**Figure 5** shows the computed temperature field at $t = 100$ s after a 1C discharge. The radial gradient is evident: the centre ($r = 0$) is warmest (~298.28 K) while the can surface is pinned at ambient (298.15 K). The total rise is small (~0.13 K) because the simulation time is short and the can is actively cooled.

![OpenFOAM Temperature Field](data/raw/test_thermal/openfoam/temperature_t100.png)
*Figure 5: OpenFOAM temperature contours at $t = 100$ s. (Left) Mid-height cross-section showing radial gradient. (Centre) Symmetry plane along the cell axis. (Right) Can surface at $r = 9$ mm, held at ambient by the Dirichlet boundary condition.*

---

## 5. Mechanics Module (MOOSE)

### 5.1 Model Formulation

The mechanical module simulates the can response to two driving loads:

1. **Internal pressure** ($p = 350$ kPa in this demo) applied to the inner surface, representing gas generation from SEI decomposition.
2. **Thermal expansion** from the temperature rise $\Delta T$ extracted from the OpenFOAM simulation.

The constitutive model is linear elastic with temperature-dependent eigenstrain:

$$
\boldsymbol{\sigma} = \mathbb{C} : (\boldsymbol{\varepsilon} - \boldsymbol{\varepsilon}^{\text{th}}), \qquad
\boldsymbol{\varepsilon}^{\text{th}} = \alpha (T - T_0) \mathbf{I}
$$

Material properties (aluminium can):
- Young's modulus: $E = 70$ GPa
- Poisson's ratio: $\nu = 0.33$
- Thermal expansion: $\alpha = 23 \times 10^{-6}$ K$^{-1}$

The mesh is a structured brick (4 × 8 × 4 cells) with displacements fixed on the bottom face and pressure applied on the left (inner) face.

### 5.2 Results — Displacement and Temperature

**Figure 6** shows the radial displacement and average temperature over 100 s. The displacement reaches 0.137 mm asymptotically — well below the 1 mm vent-trigger threshold for this benign scenario.

![Mechanics Response](data/raw/test_thermal/moose/mechanics_response.png)
*Figure 6: (Left) Radial can displacement vs time. The pressure-driven expansion plateaus at ~0.14 mm. (Right) Prescribed temperature ramp from the OpenFOAM-coupled boundary condition.*

---

## 6. Mesh Generation

**Figure 7** shows the parametric Gmsh-generated 18650 geometry at three resolutions. The mesh distinguishes the can wall from the jellyroll region, enabling future anisotropic thermal conductivity and radially varying material properties.

![Mesh Table](figures/05_mesh_table.png)
*Figure 7: Gmsh mesh statistics for the 18650 geometry at coarse, medium and fine resolutions. The medium mesh (~12 000 cells) provides a balance between accuracy and solve time.*

---

## 7. Roadmap

### Phase 1A (Completed)
- [x] SPMe electrochemistry with Prada2013 LFP parameters
- [x] OpenFOAM `laplacianFoam` thermal simulation with uniform source
- [x] MOOSE linear-elastic thermo-mechanics with prescribed temperature
- [x] One-way file-based coupling (HDF5 handoff)
- [x] Docker containerisation for OpenFOAM and MOOSE
- [x] Parametric Gmsh mesh generator

### Phase 1B (In Progress)
- [ ] **Cylindrical can mesh** in MOOSE (replace brick with actual 18650 Exodus geometry)
- [ ] **Temperature-dependent plasticity** (yield strength degradation above 80 °C)
- [ ] **Time-varying internal pressure** from PyBaMM gas generation correlation
- [ ] **Vent disk subdomain** with pressure-rupture criterion (replace displacement heuristic)
- [ ] **Two-way preCICE coupling** between OpenFOAM (surface T) and MOOSE (displaced wall)

### Phase 2 (Neural Surrogates)
- [ ] Parameter sweep dataset generation (C-rate, ambient T, vent pressure)
- [ ] Fourier Neural Operator (FNO) for thermal field regression
- [ ] U-Net for stress field super-resolution
- [ ] Real-time inference wrapper with uncertainty quantification

---

## 8. Conclusion

CellPredict demonstrates a **reproducible, containerised workflow** for lithium-ion cell abuse simulation. By chaining PyBaMM → OpenFOAM → MOOSE through a common HDF5 schema, the framework captures the essential electrochemical–thermal–mechanical couplings that govern cell failure. Phase 1A validates the individual physics modules against expected LFP behaviour; Phase 1B will introduce geometric fidelity, plasticity, and two-way coupling needed for quantitative failure prediction.

**Repository:** `github.com/your-org/cellpredict`  
**License:** MIT  
**Contact:** [your-email@institution.edu]

---

## Appendix: Running the Pipeline

```bash
# 1. Install dependencies
uv sync

# 2. Build Docker images
make build-images

# 3. Run a scenario
uv run python -m cellpredict.cli run --scenario normal_cycling --c-rate 1.0

# 4. Run tests
uv run pytest tests/ -q
```

**System requirements:**
- macOS / Linux (Apple Silicon supported via Docker Rosetta 2)
- Docker Desktop
- Python 3.12+
- ~16 GB RAM (for MOOSE + OpenFOAM containers)
