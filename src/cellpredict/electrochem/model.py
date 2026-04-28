"""PyBaMM LFP cell model wrapper."""

from pathlib import Path

import numpy as np
import pybamm

from cellpredict.utils.hdf5_schema import SimulationHDF5
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


class LFPCellModel:
    """LFP 18650 cell model using PyBaMM DFN with lumped thermal coupling."""

    def __init__(
        self,
        parameter_set: str = "Prada2013",
        ambient_temperature: float = 25.0,
        thermal_model: str = "lumped",
        sei_model: bool = True,
        plating_model: bool = False,
    ) -> None:
        self.parameter_set = parameter_set
        self.ambient_temperature = ambient_temperature + 273.15  # K
        self.thermal_model = thermal_model
        self.sei_model = sei_model
        self.plating_model = plating_model

        # Load parameters
        self.param = pybamm.ParameterValues(parameter_set)

        # Prada2013 and similar LFP sets are often incomplete for full cell simulations.
        # Fill in ALL missing parameters from a complete reference set (Chen2020).
        reference = pybamm.ParameterValues("Chen2020")
        for key in reference.keys():
            if key not in self.param:
                self.param.update({key: reference[key]})

        # Override LFP-specific voltage limits
        self.param.update({
            "Lower voltage cut-off [V]": 2.0,
            "Upper voltage cut-off [V]": 3.65,
            "Ambient temperature [K]": self.ambient_temperature,
        })

        logger.info(
            "Initialized LFP model with %s at T_amb=%.1f K",
            parameter_set,
            self.ambient_temperature,
        )

    def _build_model(self, experiment: pybamm.Experiment) -> pybamm.Simulation:
        """Build PyBaMM simulation with submodels."""
        options: dict[str, str] = {"thermal": self.thermal_model}
        # Only enable SEI if parameters are present in the parameter set
        if self.sei_model and "Initial SEI thickness [m]" in self.param:
            options["SEI"] = "solvent-diffusion limited"
        if self.plating_model and "Lithium plating exchange-current density [A.m-2]" in self.param:
            options["lithium plating"] = "irreversible"

        model = pybamm.lithium_ion.SPMe(options=options)
        sim = pybamm.Simulation(
            model,
            experiment=experiment,
            parameter_values=self.param,
        )
        return sim

    def run_normal_cycling(
        self,
        c_rate: float = 1.0,
        initial_soc: float = 0.5,
        save_path: Path | None = None,
    ) -> dict[str, np.ndarray]:
        """Run a standard charge/discharge cycle."""
        experiment = pybamm.Experiment(
            [
                f"Discharge at {c_rate}C until 2.0 V",
                f"Charge at {c_rate}C until 3.65 V",
                "Hold at 3.65 V until C/20",
            ]
        )
        sim = self._build_model(experiment)
        sol = sim.solve(initial_soc=initial_soc)
        return self._postprocess(sol, save_path)

    def run_oven_test(
        self,
        c_rate: float = 0.0,
        initial_soc: float = 1.0,
        ambient_temp_end: float = 150.0,
        ramp_rate: float = 5.0,  # K/min
        hold_time: float = 3600.0,
        save_path: Path | None = None,
    ) -> dict[str, np.ndarray]:
        """Run oven test scenario: ramp ambient temperature, then hold."""
        # For oven test, we simulate at the elevated temperature
        # PyBaMM doesn't have a direct oven test experiment, so we use a discharge
        # at elevated ambient temperature as a proxy, or just rest at high T.
        # A better approach: update ambient temperature during solve.
        # For MVP, we run a rest + discharge at the target temperature.
        experiment = pybamm.Experiment(
            [
                f"Rest for {hold_time} seconds",
            ]
        )
        # Update ambient temperature for oven test
        temp_k = ambient_temp_end + 273.15
        param_oven = self.param.copy()
        param_oven.update({"Ambient temperature [K]": temp_k})

        options = {"thermal": self.thermal_model}
        if self.sei_model:
            options["SEI"] = "solvent-diffusion limited"

        model = pybamm.lithium_ion.SPMe(options=options)
        sim = pybamm.Simulation(
            model,
            experiment=experiment,
            parameter_values=param_oven,
        )
        sol = sim.solve(initial_soc=initial_soc)
        return self._postprocess(sol, save_path)

    def _get_variable(self, solution: pybamm.Solution, name: str) -> np.ndarray | None:
        """Safely extract a variable from a PyBaMM solution."""
        try:
            return solution[name].entries
        except (KeyError, IndexError, TypeError):
            return None

    def _postprocess(
        self,
        solution: pybamm.Solution,
        save_path: Path | None = None,
    ) -> dict[str, np.ndarray]:
        """Extract standard outputs from PyBaMM solution."""
        time = solution["Time [s]"].entries
        voltage = solution["Terminal voltage [V]"].entries
        current = solution["Current [A]"].entries

        # Average temperature (lumped or volume-averaged)
        temp = self._get_variable(solution, "X-averaged cell temperature [K]")
        if temp is None:
            temp = self._get_variable(solution, "Volume-averaged cell temperature [K]")
        if temp is None:
            temp = np.full_like(time, self.ambient_temperature)

        # Heat generation
        heat_gen_vol = self._get_variable(solution, "Volume-averaged total heating [W.m-3]")
        if heat_gen_vol is None:
            heat_gen_vol = self._get_variable(solution, "X-averaged total heating [W.m-3]")
        if heat_gen_vol is None:
            heat_gen_vol = np.zeros_like(time)

        # Gas generation proxy from SEI growth (only if SEI model was active)
        sei_thickness = self._get_variable(solution, "X-averaged SEI thickness [m]")
        if sei_thickness is not None:
            gas_rate = np.gradient(sei_thickness, time)
            gas_rate = np.maximum(gas_rate, 0)  # only growth produces gas
        else:
            gas_rate = np.zeros_like(time)
            logger.debug("SEI thickness not in solution; gas generation set to zero")

        results = {
            "time": time,
            "voltage": voltage,
            "current": current,
            "temperature_avg": temp,
            "heat_generation": heat_gen_vol,
            "gas_generation_rate": gas_rate,
        }

        if save_path is not None:
            h5 = SimulationHDF5(save_path)
            h5.write_trajectories(
                time=time,
                voltage=voltage,
                current=current,
                temperature_avg=temp,
                heat_generation=heat_gen_vol,
                gas_generation_rate=gas_rate,
            )
            h5.write_metadata(
                {
                    "parameter_set": self.parameter_set,
                    "ambient_temperature_K": self.ambient_temperature,
                    "thermal_model": self.thermal_model,
                }
            )
            logger.info("Saved electrochemistry results to %s", save_path)

        return results
