"""Tests for thermal module."""

from pathlib import Path

import numpy as np
import pytest

from cellpredict.thermal.openfoam_runner import (
    BLOCKMESH_DICT,
    CONTROL_DICT_LAPLACIAN,
    FV_SCHEMES,
    FV_SOLUTION,
    PHYSICAL_PROPERTIES,
    build_laplacian_case,
)


def test_build_laplacian_case(tmp_path: Path) -> None:
    from cellpredict.utils.hdf5_schema import SimulationHDF5

    ec_h5 = tmp_path / "ec.h5"
    h5 = SimulationHDF5(ec_h5)
    h5.write_trajectories(
        time=np.linspace(0, 100, 21),
        voltage=np.ones(21) * 3.2,
        current=np.ones(21) * 1.5,
        temperature_avg=np.ones(21) * 298.15,
        heat_generation=np.ones(21) * 5000.0,
    )

    case_dir = tmp_path / "openfoam_case"
    result = build_laplacian_case(
        case_dir=case_dir,
        electrochem_h5=ec_h5,
        ambient_temp=298.15,
        end_time=100.0,
        dt=5.0,
    )
    assert result == case_dir
    assert (case_dir / "system" / "blockMeshDict").exists()
    assert (case_dir / "system" / "controlDict").exists()
    assert (case_dir / "system" / "fvSchemes").exists()
    assert (case_dir / "system" / "fvSolution").exists()
    assert (case_dir / "constant" / "physicalProperties").exists()
    assert (case_dir / "constant" / "fvModels").exists()
    assert (case_dir / "0" / "T").exists()


def test_blockmesh_dict_formatting() -> None:
    content = BLOCKMESH_DICT.format(r_can=9e-3, h=65e-3, nx=10, ny=40, nz=10)
    assert "0.009" in content
    assert "0.065" in content
    assert "FoamFile" in content


def test_control_dict_formatting() -> None:
    content = CONTROL_DICT_LAPLACIAN.format(end_time=100.0, delta_t=5.0, write_interval=5.0)
    assert "endTime         100.0" in content
    assert "deltaT          5.0" in content
    assert "laplacianFoam" in content


def test_physical_properties_formatting() -> None:
    content = PHYSICAL_PROPERTIES.format(thermal_diffusivity=1e-6)
    assert "1e-06" in content or "1e-6" in content
    assert "physicalProperties" in content


def test_fv_schemes_contains_required_sections() -> None:
    assert "ddtSchemes" in FV_SCHEMES
    assert "laplacianSchemes" in FV_SCHEMES


def test_fv_solution_contains_simple() -> None:
    assert "SIMPLE" in FV_SOLUTION
    assert "PCG" in FV_SOLUTION
