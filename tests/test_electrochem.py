"""Tests for electrochemistry module."""

from pathlib import Path

import numpy as np
import pytest

from cellpredict.electrochem.model import LFPCellModel


def test_lfp_model_instantiation() -> None:
    model = LFPCellModel()
    assert model.parameter_set == "Prada2013"


def test_normal_cycling_runs() -> None:
    model = LFPCellModel(ambient_temperature=25.0)
    results = model.run_normal_cycling(c_rate=0.5, initial_soc=0.5)
    assert "time" in results
    assert "voltage" in results
    assert len(results["time"]) == len(results["voltage"])
    assert np.all(results["voltage"] >= 2.0)
    assert np.all(results["voltage"] <= 3.66)


def test_oven_test_runs() -> None:
    model = LFPCellModel(ambient_temperature=25.0)
    results = model.run_oven_test(initial_soc=1.0, ambient_temp_end=150.0)
    assert "time" in results
    assert "temperature_avg" in results
    # Temperature should rise above ambient
    assert results["temperature_avg"].max() > 298.0


def test_save_to_hdf5(tmp_path: Path) -> None:
    output = tmp_path / "test.h5"
    model = LFPCellModel()
    model.run_normal_cycling(c_rate=1.0, initial_soc=0.5, save_path=output)
    assert output.exists()
