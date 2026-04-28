"""Pipeline orchestrator for one-way file-based handoffs."""

from pathlib import Path

from cellpredict.electrochem.model import LFPCellModel
from cellpredict.geometry.mesh_generator import generate_18650_mesh
from cellpredict.mechanics.moose_runner import run_mechanics_simulation
from cellpredict.thermal.openfoam_runner import run_thermal_simulation
from cellpredict.utils.config import ScenarioConfig
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


class SimulationPipeline:
    """Orchestrate PyBaMM → OpenFOAM → MOOSE with HDF5 handoffs."""

    def __init__(self, config: ScenarioConfig) -> None:
        self.config = config
        self.run_dir = config.get_run_dir()

    def run_electrochem(self) -> Path:
        """Run PyBaMM and return path to HDF5 output."""
        ec = self.config.electrochem
        output = self.run_dir / "electrochem.h5"
        logger.info("Running electrochemistry: %s", self.config.scenario_type)

        model = LFPCellModel(
            parameter_set=ec.parameter_set,
            ambient_temperature=ec.ambient_temperature,
            thermal_model=ec.thermal_model,
            sei_model=ec.sei_model,
            plating_model=ec.plating_model,
        )

        if self.config.scenario_type == "normal_cycling":
            model.run_normal_cycling(
                c_rate=ec.c_rate,
                initial_soc=ec.initial_soc,
                save_path=output,
            )
        elif self.config.scenario_type == "oven_test":
            model.run_oven_test(
                initial_soc=ec.initial_soc,
                save_path=output,
            )
        else:
            raise NotImplementedError(f"Scenario {self.config.scenario_type} not yet implemented")

        logger.info("Electrochemistry complete: %s", output)
        return output

    def run_meshing(self) -> Path:
        """Generate mesh and return path to mesh file."""
        geo = self.config.geometry
        mesh_dir = self.run_dir / "mesh"
        logger.info("Generating mesh (resolution=%s)...", geo.resolution)
        msh_path = generate_18650_mesh(
            output_path=mesh_dir,
            diameter=geo.cell_diameter,
            height=geo.cell_height,
            can_thickness=geo.can_thickness,
            resolution=geo.resolution,
        )
        logger.info("Mesh complete: %s", msh_path)
        return msh_path

    def run_thermal(self, electrochem_h5: Path) -> Path:
        """Run OpenFOAM thermal simulation with PyBaMM heat source."""
        output = self.run_dir / "thermal.h5"
        case_dir = self.run_dir / "openfoam_case"
        th = self.config.thermal
        logger.info("Running thermal simulation: %s", case_dir)
        return run_thermal_simulation(
            case_dir=case_dir,
            electrochem_h5=electrochem_h5,
            output_h5=output,
            ambient_temp=th.ambient_temperature + 273.15,
            end_time=th.max_time,
            dt=th.time_step,
        )

    def run_mechanics(self, thermal_h5: Path) -> Path:
        """Run MOOSE mechanical simulation with thermal BC."""
        output = self.run_dir / "mechanical.h5"
        case_dir = self.run_dir / "moose_case"
        mech = self.config.mechanics
        logger.info("Running mechanics simulation: %s", case_dir)
        return run_mechanics_simulation(
            case_dir=case_dir,
            thermal_h5=thermal_h5,
            output_h5=output,
            pressure=mech.vent_pressure_threshold * 0.1,  # 10% of rupture for demo
            initial_temp=self.config.thermal.ambient_temperature + 273.15,
            end_time=mech.max_time,
            dt=60.0,
        )

    def run(self) -> dict[str, Path]:
        """Run full pipeline and return paths to all outputs."""
        logger.info("Starting pipeline: %s (%s)", self.config.name, self.config.scenario_type)
        ec_path = self.run_electrochem()
        mesh_path = self.run_meshing()
        thermal_path = self.run_thermal(ec_path)
        mech_path = self.run_mechanics(thermal_path)
        logger.info("Pipeline complete. Outputs in %s", self.run_dir)
        return {
            "electrochem": ec_path,
            "mesh": mesh_path,
            "thermal": thermal_path,
            "mechanical": mech_path,
        }
