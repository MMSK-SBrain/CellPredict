"""Parameterized 18650 mesh generation using Gmsh."""

import subprocess
import sys
from pathlib import Path

import numpy as np

from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()

# Default 18650 dimensions (meters)
DEFAULT_DIAMETER = 18.0e-3
DEFAULT_HEIGHT = 65.0e-3
DEFAULT_CAN_THICKNESS = 0.25e-3

# Resolution presets (approximate cell counts)
RESOLUTION_PRESETS = {
    "coarse": {
        "jellyroll_lc": 2.0e-3,
        "can_lc": 1.0e-3,
        "air_lc": 5.0e-3,
    },
    "medium": {
        "jellyroll_lc": 1.0e-3,
        "can_lc": 0.5e-3,
        "air_lc": 2.5e-3,
    },
    "fine": {
        "jellyroll_lc": 0.5e-3,
        "can_lc": 0.25e-3,
        "air_lc": 1.0e-3,
    },
}


def _write_geo_file(
    path: Path,
    diameter: float,
    height: float,
    can_thickness: float,
    lc: dict[str, float],
    include_air_domain: bool = True,
    air_gap: float = 20.0e-3,
) -> None:
    """Write a Gmsh .geo file for 18650 geometry."""
    r_can_outer = diameter / 2
    r_can_inner = r_can_outer - can_thickness
    h = height

    lines = [
        f'// 18650 parameterized geometry',
        f'cell_diameter = {diameter};',
        f'cell_height = {height};',
        f'can_thickness = {can_thickness};',
        f'r_can_outer = {r_can_outer};',
        f'r_can_inner = {r_can_inner};',
        f'h = {h};',
        f'lc_jellyroll = {lc["jellyroll_lc"]};',
        f'lc_can = {lc["can_lc"]};',
        f'',
        f'// Points for axisymmetric cross-section (x=radius, y=height)',
        f'Point(1) = {{0, 0, 0, lc_jellyroll}};',
        f'Point(2) = {{r_can_inner, 0, 0, lc_jellyroll}};',
        f'Point(3) = {{r_can_outer, 0, 0, lc_can}};',
        f'Point(4) = {{r_can_outer, h, 0, lc_can}};',
        f'Point(5) = {{r_can_inner, h, 0, lc_jellyroll}};',
        f'Point(6) = {{0, h, 0, lc_jellyroll}};',
        f'',
        f'// Lines',
        f'Line(1) = {{1, 2}};',
        f'Line(2) = {{2, 3}};',
        f'Line(3) = {{3, 4}};',
        f'Line(4) = {{4, 5}};',
        f'Line(5) = {{5, 6}};',
        f'Line(6) = {{6, 1}};',
        f'',
        f'// Line loops and surfaces',
        f'Line Loop(1) = {{1, 2, 3, 4, 5, 6}};',
        f'Plane Surface(1) = {{1}};',
        f'',
        f'// Physical groups',
        f'Physical Surface("jellyroll") = {{1}};',
        f'Physical Curve("can_outer") = {{3}};',
        f'Physical Curve("can_top") = {{4}};',
        f'Physical Curve("can_bottom") = {{2}};',
        f'Physical Curve("symmetry_axis") = {{1, 5, 6}};',
    ]

    if include_air_domain:
        r_air = r_can_outer + air_gap
        h_air_bottom = -air_gap
        h_air_top = h + air_gap
        lc_air = lc["air_lc"]
        lines.extend([
            f'',
            f'// Air domain',
            f'Point(10) = {{0, {h_air_bottom}, 0, {lc_air}}};',
            f'Point(11) = {{r_air, {h_air_bottom}, 0, {lc_air}}};',
            f'Point(12) = {{r_air, {h_air_top}, 0, {lc_air}}};',
            f'Point(13) = {{0, {h_air_top}, 0, {lc_air}}};',
            f'',
            f'Line(10) = {{10, 11}};',
            f'Line(11) = {{11, 12}};',
            f'Line(12) = {{12, 13}};',
            f'Line(13) = {{13, 10}};',
            f'',
            f'Line Loop(2) = {{10, 11, 12, 13}};',
            f'Plane Surface(2) = {{2, 1}};  // Air minus cell',
            f'',
            f'Physical Surface("air") = {{2}};',
            f'Physical Curve("air_outer") = {{11}};',
            f'Physical Curve("air_top") = {{12}};',
            f'Physical Curve("air_bottom") = {{10}};',
        ])

    lines.extend([
        f'',
        f'// 2D mesh (axisymmetric) or extrude for 3D',
        f'Mesh 2;',
        f'RecombineMesh;',
    ])

    path.write_text("\n".join(lines))


def generate_18650_mesh(
    output_path: Path,
    diameter: float = DEFAULT_DIAMETER,
    height: float = DEFAULT_HEIGHT,
    can_thickness: float = DEFAULT_CAN_THICKNESS,
    resolution: str = "medium",
    include_air: bool = True,
    dim: int = 3,
) -> Path:
    """Generate a parameterized 18650 mesh.

    Args:
        output_path: Directory to write mesh files.
        diameter: Cell diameter (m).
        height: Cell height (m).
        can_thickness: Can wall thickness (m).
        resolution: "coarse", "medium", or "fine".
        include_air: Whether to include surrounding air domain.
        dim: 2 for axisymmetric cross-section, 3 for full extruded mesh.

    Returns:
        Path to the generated .msh file.
    """
    output_path = Path(output_path)
    output_path.mkdir(parents=True, exist_ok=True)

    if resolution not in RESOLUTION_PRESETS:
        raise ValueError(f"Unknown resolution: {resolution}")
    lc = RESOLUTION_PRESETS[resolution]

    geo_file = output_path / "geometry.geo"
    msh_file = output_path / f"18650_{resolution}.msh"

    _write_geo_file(geo_file, diameter, height, can_thickness, lc, include_air)
    logger.info("Written Gmsh geometry to %s", geo_file)

    # Run Gmsh
    gmsh_cmd = ["gmsh", "-2", str(geo_file), "-o", str(msh_file)]
    if dim == 3:
        gmsh_cmd = ["gmsh", "-3", str(geo_file), "-o", str(msh_file)]

    logger.info("Running: %s", " ".join(gmsh_cmd))
    try:
        subprocess.run(gmsh_cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError:
        logger.error("gmsh not found in PATH. Trying Docker fallback...")
        docker_cmd = [
            "docker", "run", "--rm",
            "-v", f"{output_path.absolute()}:/work",
            "cellpredict-gmsh:latest",
            "-m", "gmsh",
        ] + gmsh_cmd[1:]
        subprocess.run(docker_cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        logger.error("Gmsh failed: %s", e.stderr)
        raise

    logger.info("Mesh generated: %s", msh_file)
    return msh_file
