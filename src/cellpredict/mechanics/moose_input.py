"""MOOSE thermo-mechanical input deck generator and runner."""

import shutil
import subprocess
from pathlib import Path

from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()

MOOSE_TEMPLATE = """# Thermo-mechanical model of 18650 can with internal pressure

[Mesh]
  type = FileMesh
  file = {mesh_file}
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
  [temperature]
    initial_condition = {initial_temperature}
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
  [heat_conduction]
    type = HeatConduction
    variable = temperature
  []
  [heat_dt]
    type = HeatConductionTimeDerivative
    variable = temperature
  []
[]

[Materials]
  [elasticity_tensor]
    type = ComputeIsotropicElasticityTensor
    youngs_modulus = {youngs_modulus}
    poissons_ratio = {poissons_ratio}
  []
  [thermal_expansion]
    type = ComputeThermalExpansionEigenstrain
    thermal_expansion_coeff = {thermal_expansion}
    stress_free_temperature = {stress_free_temperature}
    eigenstrain_name = thermal_expansion
  []
  [stress]
    type = ComputeLinearElasticStress
  []
  [heat_conductivity]
    type = HeatConductionMaterial
    thermal_conductivity = {thermal_conductivity}
    specific_heat = {specific_heat}
  []
[]

[BCs]
  [fix_x]
    type = DirichletBC
    variable = disp_x
    boundary = 'bottom'
    value = 0
  []
  [fix_y]
    type = DirichletBC
    variable = disp_y
    boundary = 'bottom'
    value = 0
  []
  [fix_z]
    type = DirichletBC
    variable = disp_z
    boundary = 'bottom'
    value = 0
  []
  [can_temp]
    type = FunctionDirichletBC
    variable = temperature
    boundary = 'can_outer'
    function = can_temperature
  []
[]

[Functions]
  [can_temperature]
    type = ParsedFunction
    expression = '{initial_temperature} + {temp_rise} * t / {end_time}'
  []
  [internal_pressure]
    type = ParsedFunction
    expression = '{pressure} * (t < {end_time} ? 1 : 0)'
  []
[]

[DiracKernels]
  [pressure_load]
    type = ConstantPointSource
    variable = disp_x
    point = '0 0 0'
    value = 0
  []
[]

[Postprocessors]
  [max_disp]
    type = NodalMaxValue
    variable = disp_x
  []
  [max_stress]
    type = ElementExtremeValue
    variable = stress_xx
  []
  [avg_temp]
    type = ElementAverageValue
    variable = temperature
  []
[]

[Preconditioning]
  [smp]
    type = SMP
    full = true
  []
[]

[Executioner]
  type = Transient
  solve_type = NEWTON
  petsc_options_iname = '-pc_type -pc_factor_mat_solver_package'
  petsc_options_value = 'lu mumps'
  nl_abs_tol = 1e-8
  nl_rel_tol = 1e-6
  l_max_its = 50
  start_time = 0
  end_time = {end_time}
  dt = {dt}
[]

[Outputs]
  exodus = true
  csv = true
  [Console]
    type = Console
    output_file = false
  []
[]
"""


def generate_moose_input(
    output_path: Path,
    mesh_file: str = "cell.e",
    youngs_modulus: float = 70e9,
    poissons_ratio: float = 0.33,
    thermal_expansion: float = 23e-6,
    thermal_conductivity: float = 200.0,
    specific_heat: float = 900.0,
    initial_temperature: float = 298.15,
    stress_free_temperature: float = 298.15,
    temp_rise: float = 50.0,
    pressure: float = 1e6,
    end_time: float = 3600.0,
    dt: float = 60.0,
) -> Path:
    """Generate a MOOSE input file for can thermo-mechanics.

    Args:
        output_path: Path to write the input file.
        mesh_file: Exodus mesh file name.
        youngs_modulus: Young's modulus (Pa).
        poissons_ratio: Poisson's ratio.
        thermal_expansion: Thermal expansion coefficient (1/K).
        thermal_conductivity: Thermal conductivity (W/m/K).
        specific_heat: Specific heat (J/kg/K).
        initial_temperature: Initial temperature (K).
        stress_free_temperature: Stress-free temperature (K).
        temp_rise: Temperature rise applied to can (K).
        pressure: Internal pressure (Pa).
        end_time: Simulation end time (s).
        dt: Time step (s).

    Returns:
        Path to the generated input file.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    content = MOOSE_TEMPLATE.format(
        mesh_file=mesh_file,
        youngs_modulus=youngs_modulus,
        poissons_ratio=poissons_ratio,
        thermal_expansion=thermal_expansion,
        thermal_conductivity=thermal_conductivity,
        specific_heat=specific_heat,
        initial_temperature=initial_temperature,
        stress_free_temperature=stress_free_temperature,
        temp_rise=temp_rise,
        pressure=pressure,
        end_time=end_time,
        dt=dt,
    )
    output_path.write_text(content)
    logger.info("Generated MOOSE input: %s", output_path)
    return output_path


def run_moose_case(case_dir: Path, input_file: str = "mechanics.i") -> None:
    """Run a MOOSE case in the Docker container."""
    case_dir = case_dir.absolute()
    logger.info("Running MOOSE case: %s/%s", case_dir, input_file)

    cmd = [
        "docker", "run", "--rm",
        "-v", f"{case_dir}:/case",
        "-w", "/case",
        "cellpredict-moose:latest",
        "-c", f"moose-opt -i {input_file}",
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    logger.info("MOOSE simulation complete")
