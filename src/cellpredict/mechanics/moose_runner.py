"""MOOSE mechanical case runner with real execution via Docker."""

import csv
import shutil
import subprocess
from pathlib import Path

import numpy as np

from cellpredict.utils.hdf5_schema import SimulationHDF5
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()

MOOSE_INPUT_TEMPLATE = """# Thermo-mechanical model of 18650 can with internal pressure
# Uses traditional MOOSE syntax compatible with idaholab/moose:latest

[Mesh]
  type = GeneratedMesh
  dim = 3
  nx = {nx}
  ny = {ny}
  nz = {nz}
  xmax = {r_can}
  ymax = {h}
  zmax = {r_can}
[]

[GlobalParams]
  displacements = 'disp_x disp_y disp_z'
[]

[Variables]
  [disp_x]
  []
  [disp_y]
  []
  [disp_z]
  []
[]

[AuxVariables]
  [temperature]
    initial_condition = {initial_temp}
  []
[]

[AuxKernels]
  [temp_aux]
    type = FunctionAux
    variable = temperature
    function = can_temp_func
  []
[]

[Kernels]
  [stress_x]
    type = StressDivergenceTensors
    variable = disp_x
    component = 0
  []
  [stress_y]
    type = StressDivergenceTensors
    variable = disp_y
    component = 1
  []
  [stress_z]
    type = StressDivergenceTensors
    variable = disp_z
    component = 2
  []
[]

[BCs]
  [fix_bottom_x]
    type = DirichletBC
    variable = disp_x
    boundary = 'bottom'
    value = 0
  []
  [fix_bottom_y]
    type = DirichletBC
    variable = disp_y
    boundary = 'bottom'
    value = 0
  []
  [fix_bottom_z]
    type = DirichletBC
    variable = disp_z
    boundary = 'bottom'
    value = 0
  []
  [pressure]
    type = Pressure
    variable = disp_x
    boundary = 'left'
    factor = {pressure}
  []
[]

[Functions]
  [can_temp_func]
    type = ParsedFunction
    expression = '{initial_temp} + ({delta_temp} * t / {end_time})'
  []
[]

[Materials]
  [elasticity_tensor]
    type = ComputeIsotropicElasticityTensor
    youngs_modulus = {youngs_modulus}
    poissons_ratio = {poissons_ratio}
  []
  [strain]
    type = ComputeSmallStrain
  []
  [thermal_strain]
    type = ComputeThermalExpansionEigenstrain
    thermal_expansion_coeff = {alpha}
    stress_free_temperature = {initial_temp}
    temperature = temperature
    eigenstrain_name = thermal_expansion
  []
  [stress]
    type = ComputeLinearElasticStress
  []
[]

[Postprocessors]
  [max_disp]
    type = NodalMaxValue
    variable = disp_x
  []
  [avg_temp]
    type = ElementAverageValue
    variable = temperature
  []
[]

[Executioner]
  type = Transient
  solve_type = NEWTON
  nl_abs_tol = 1e-8
  nl_rel_tol = 1e-6
  l_max_its = 50
  start_time = 0
  end_time = {end_time}
  dt = {dt}
[]

[Outputs]
  csv = true
  exodus = true
  [Console]
    type = Console
    output_file = false
  []
[]
"""


def build_moose_case(
    case_dir: Path,
    thermal_h5: Path | None = None,
    pressure: float = 1e6,
    initial_temp: float = 298.15,
    delta_temp: float = 50.0,
    end_time: float = 3600.0,
    dt: float = 60.0,
) -> Path:
    """Build a simplified MOOSE thermo-mechanical case.

    Uses a generated brick mesh approximating the cell as a rectangular prism.
    In Phase 1B this will be replaced with the actual 18650 cylindrical mesh.
    """
    case_dir = Path(case_dir)
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True)

    # If thermal HDF5 provided, extract max surface temperature
    if thermal_h5 is not None and thermal_h5.exists():
        try:
            h5 = SimulationHDF5(thermal_h5)
            attrs = h5.read_attrs("scalars")
            delta_temp = float(attrs.get("max_temperature", initial_temp + 50)) - initial_temp
        except Exception as e:
            logger.warning("Could not read thermal HDF5: %s", e)

    r_can = 9.0e-3
    h = 65.0e-3

    content = MOOSE_INPUT_TEMPLATE.format(
        r_can=r_can,
        h=h,
        nx=4,
        ny=8,
        nz=4,
        initial_temp=initial_temp,
        delta_temp=max(delta_temp, 1.0),
        end_time=end_time,
        dt=dt,
        pressure=pressure,
        youngs_modulus=70e9,
        poissons_ratio=0.33,
        alpha=23e-6,
    )

    input_file = case_dir / "mechanics.i"
    input_file.write_text(content)
    logger.info("Built MOOSE case in %s", case_dir)
    return input_file


def run_moose_docker(case_dir: Path, input_file: str = "mechanics.i") -> None:
    """Run MOOSE in the Docker container."""
    case_dir = case_dir.absolute()
    logger.info("Running MOOSE in Docker for %s", case_dir)

    # The official idaholab/moose image uses combined-opt as the main executable
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{case_dir}:/case",
        "-w", "/case",
        "cellpredict-moose:latest",
        "-c", f"/opt/moose/bin/combined-opt -i {input_file} --color off",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error("MOOSE failed: %s", result.stderr)
        raise RuntimeError("MOOSE failed")
    logger.info("MOOSE simulation complete")


def postprocess_moose(case_dir: Path, input_file: str = "mechanics.i") -> dict:
    """Extract max displacement from MOOSE CSV output."""
    case_dir = Path(case_dir)
    # MOOSE writes {input_file}_out.csv by default
    csv_file = case_dir / f"{Path(input_file).stem}_out.csv"

    if not csv_file.exists():
        logger.warning("MOOSE CSV not found: %s", csv_file)
        return {"time": np.array([]), "max_disp": np.array([])}

    times, disps = [], []
    with open(csv_file) as f:
        reader = csv.DictReader(f)
        for row in reader:
            times.append(float(row["time"]))
            disps.append(float(row["max_disp"]))

    return {
        "time": np.array(times),
        "max_disp": np.array(disps),
    }


def run_mechanics_simulation(
    case_dir: Path,
    thermal_h5: Path,
    output_h5: Path,
    pressure: float = 1e6,
    initial_temp: float = 298.15,
    end_time: float = 3600.0,
    dt: float = 60.0,
) -> Path:
    """End-to-end MOOSE mechanical simulation."""
    build_moose_case(case_dir, thermal_h5, pressure, initial_temp, 50.0, end_time, dt)
    run_moose_docker(case_dir)
    results = postprocess_moose(case_dir)

    h5 = SimulationHDF5(output_h5)
    if len(results["time"]) > 0:
        h5.write_trajectories(
            time=results["time"],
            voltage=np.zeros_like(results["time"]),
            current=np.zeros_like(results["time"]),
            temperature_avg=np.zeros_like(results["time"]),
            heat_generation=np.zeros_like(results["time"]),
        )
        max_disp = float(results["max_disp"].max()) if len(results["max_disp"]) > 0 else 0.0
        h5.write_scalars(
            max_temperature=initial_temp,
            max_displacement=max_disp,
            vent_triggered=max_disp > 1.0e-3,  # simplistic criterion
        )
    else:
        h5.write_metadata({"status": "postprocessing_failed"})

    logger.info("Mechanical HDF5 written to %s", output_h5)
    return output_h5
