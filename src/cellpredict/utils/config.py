"""Configuration management for CellPredict."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class ElectrochemConfig(BaseModel):
    """Electrochemistry simulation configuration."""

    chemistry: Literal["LFP", "NMC", "NCA"] = "LFP"
    parameter_set: str = "Prada2013"
    c_rate: float = 1.0
    ambient_temperature: float = 25.0  # °C
    initial_soc: float = 0.5
    thermal_model: Literal["lumped", "x-lumped", "x-full"] = "lumped"
    sei_model: bool = True
    plating_model: bool = False


class GeometryConfig(BaseModel):
    """Geometry and meshing configuration."""

    cell_diameter: float = 18.0e-3  # m
    cell_height: float = 65.0e-3  # m
    can_thickness: float = 0.25e-3  # m
    vent_diameter: float = 3.0e-3  # m
    vent_thickness: float = 0.1e-3  # m
    resolution: Literal["coarse", "medium", "fine"] = "medium"


class ThermalConfig(BaseModel):
    """Thermal simulation configuration."""

    solver: Literal["chtMultiRegionFoam", "buoyantBoussinesqPimpleFoam"] = "chtMultiRegionFoam"
    max_time: float = 3600.0  # s
    time_step: float = 0.1  # s
    ambient_temperature: float = 25.0  # °C
    heat_transfer_coefficient: float = 5.0  # W/m^2/K natural convection
    radiation_emissivity: float = 0.8


class MechanicsConfig(BaseModel):
    """Mechanical simulation configuration."""

    material: str = "aluminum_6061"
    vent_pressure_threshold: float = 3.5e6  # Pa
    max_time: float = 3600.0  # s


class ScenarioConfig(BaseModel):
    """Top-level scenario configuration."""

    name: str
    scenario_type: Literal["normal_cycling", "oven_test", "external_short", "overcharge", "internal_short"]
    electrochem: ElectrochemConfig = Field(default_factory=ElectrochemConfig)
    geometry: GeometryConfig = Field(default_factory=GeometryConfig)
    thermal: ThermalConfig = Field(default_factory=ThermalConfig)
    mechanics: MechanicsConfig = Field(default_factory=MechanicsConfig)
    output_dir: Path = Path("data/raw")

    def get_run_dir(self) -> Path:
        """Return the run directory for this scenario."""
        run_dir = self.output_dir / self.scenario_type / self.name
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir
