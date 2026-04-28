"""HDF5 schema for simulator output exchange."""

from pathlib import Path
from typing import Any

import h5py
import numpy as np


class SimulationHDF5:
    """Well-compatible(ish) HDF5 writer/reader for simulation data."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def write_trajectories(
        self,
        time: np.ndarray,
        voltage: np.ndarray,
        current: np.ndarray,
        temperature_avg: np.ndarray,
        heat_generation: np.ndarray,
        gas_generation_rate: np.ndarray | None = None,
    ) -> None:
        """Write electrochemistry trajectory data."""
        with h5py.File(self.path, "a") as f:
            grp = f.require_group("trajectories")
            for name, data in [
                ("time", time),
                ("voltage", voltage),
                ("current", current),
                ("temperature_avg", temperature_avg),
                ("heat_generation", heat_generation),
            ]:
                if name in grp:
                    del grp[name]
                grp.create_dataset(name, data=data, compression="gzip")
            if gas_generation_rate is not None:
                if "gas_generation_rate" in grp:
                    del grp["gas_generation_rate"]
                grp.create_dataset("gas_generation_rate", data=gas_generation_rate, compression="gzip")

    def write_scalars(
        self,
        max_temperature: float,
        max_displacement: float,
        vent_triggered: bool,
        vent_time: float | None = None,
    ) -> None:
        """Write scalar summary values."""
        with h5py.File(self.path, "a") as f:
            grp = f.require_group("scalars")
            for key, value in [
                ("max_temperature", max_temperature),
                ("max_displacement", max_displacement),
                ("vent_triggered", vent_triggered),
            ]:
                if key in grp.attrs:
                    del grp.attrs[key]
                grp.attrs[key] = value
            if vent_time is not None:
                if "vent_time" in grp.attrs:
                    del grp.attrs["vent_time"]
                grp.attrs["vent_time"] = vent_time

    def write_metadata(self, metadata: dict[str, Any]) -> None:
        """Write scenario metadata as HDF5 attributes."""
        with h5py.File(self.path, "a") as f:
            grp = f.require_group("metadata")
            for key, value in metadata.items():
                if key in grp.attrs:
                    del grp.attrs[key]
                if isinstance(value, (list, tuple)):
                    value = np.array(value)
                grp.attrs[key] = value

    def read_group(self, group_name: str) -> dict[str, np.ndarray]:
        """Read all datasets from a group."""
        data: dict[str, np.ndarray] = {}
        with h5py.File(self.path, "r") as f:
            grp = f[group_name]
            for key in grp.keys():
                data[key] = grp[key][()]
        return data

    def read_attrs(self, group_name: str) -> dict[str, Any]:
        """Read all attributes from a group."""
        with h5py.File(self.path, "r") as f:
            grp = f[group_name]
            return dict(grp.attrs)
