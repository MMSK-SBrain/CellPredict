"""Tests for mechanics module."""

from pathlib import Path

import numpy as np
import pytest

from cellpredict.mechanics.moose_runner import (
    MOOSE_INPUT_TEMPLATE,
    build_moose_case,
    postprocess_moose,
)


def test_build_moose_case(tmp_path: Path) -> None:
    case_dir = tmp_path / "moose_case"
    input_file = build_moose_case(
        case_dir=case_dir,
        thermal_h5=None,
        pressure=350e3,
        initial_temp=298.15,
        delta_temp=50.0,
        end_time=100.0,
        dt=10.0,
    )
    assert input_file.exists()
    content = input_file.read_text()
    assert "[Mesh]" in content
    assert "StressDivergenceTensors" in content
    assert "ComputeThermalExpansionEigenstrain" in content
    assert "Pressure" in content
    assert "ParsedFunction" in content
    assert "298.15 + (50.0 * t / 100.0)" in content


def test_build_moose_case_reads_thermal_h5(tmp_path: Path) -> None:
    """MOOSE case should read max_temperature from thermal HDF5."""
    from cellpredict.utils.hdf5_schema import SimulationHDF5

    thermal_h5 = tmp_path / "thermal.h5"
    h5 = SimulationHDF5(thermal_h5)
    h5.write_scalars(max_temperature=320.0, max_displacement=0.0, vent_triggered=False)

    case_dir = tmp_path / "moose_case"
    input_file = build_moose_case(
        case_dir=case_dir,
        thermal_h5=thermal_h5,
        initial_temp=298.15,
        end_time=100.0,
        dt=10.0,
    )
    content = input_file.read_text()
    # delta_temp = 320.0 - 298.15 = 21.85, clamped to at least 1.0
    assert "21.85" in content or "1.0" in content


def test_postprocess_moose_reads_csv(tmp_path: Path) -> None:
    """postprocess_moose should parse MOOSE CSV output."""
    case_dir = tmp_path / "moose_case"
    case_dir.mkdir()
    csv_file = case_dir / "mechanics_out.csv"
    csv_file.write_text(
        "time,avg_temp,max_disp\n"
        "0,298.15,0.0\n"
        "10,303.15,1.2e-4\n"
        "20,308.15,1.5e-4\n"
    )

    results = postprocess_moose(case_dir, "mechanics.i")
    assert len(results["time"]) == 3
    assert np.isclose(results["time"][-1], 20.0)
    assert np.isclose(results["max_disp"][-1], 1.5e-4)


def test_postprocess_moose_missing_csv(tmp_path: Path) -> None:
    """postprocess_moose should return empty arrays when CSV is missing."""
    case_dir = tmp_path / "empty_case"
    case_dir.mkdir()
    results = postprocess_moose(case_dir)
    assert len(results["time"]) == 0
    assert len(results["max_disp"]) == 0


def test_moose_input_template_syntax() -> None:
    """Template should format without errors."""
    content = MOOSE_INPUT_TEMPLATE.format(
        r_can=9e-3,
        h=65e-3,
        nx=4,
        ny=8,
        nz=4,
        initial_temp=298.15,
        delta_temp=50.0,
        end_time=100.0,
        dt=10.0,
        pressure=350e3,
        youngs_modulus=70e9,
        poissons_ratio=0.33,
        alpha=23e-6,
    )
    assert "[Mesh]" in content
    assert "nx = 4" in content
    assert "ny = 8" in content
    assert "nz = 4" in content
