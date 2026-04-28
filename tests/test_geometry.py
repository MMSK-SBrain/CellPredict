"""Tests for geometry module."""

from pathlib import Path

import pytest

from cellpredict.geometry.mesh_generator import generate_18650_mesh


def test_generate_mesh_medium(tmp_path: Path) -> None:
    msh = generate_18650_mesh(output_path=tmp_path, resolution="medium", dim=2)
    assert msh.exists()
    assert msh.stat().st_size > 0


def test_generate_mesh_all_resolutions(tmp_path: Path) -> None:
    for res in ["coarse", "medium", "fine"]:
        out = tmp_path / res
        msh = generate_18650_mesh(output_path=out, resolution=res, dim=2)
        assert msh.exists()
