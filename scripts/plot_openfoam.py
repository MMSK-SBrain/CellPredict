"""Plot OpenFOAM thermal simulation results."""

import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def read_openfoam_field(case_dir: Path, field_name: str, time: str) -> np.ndarray:
    """Read an OpenFOAM scalar field file."""
    field_file = case_dir / time / field_name
    content = field_file.read_text()

    # Find the nonuniform List<scalar> section
    match = re.search(r"nonuniform List<scalar>\s*\n(\d+)\s*\n\((.*?)\)", content, re.DOTALL)
    if not match:
        raise ValueError(f"Could not parse field {field_name} at time {time}")

    n_values = int(match.group(1))
    values_str = match.group(2).strip()
    values = np.fromstring(values_str, sep="\n")
    assert len(values) == n_values, f"Expected {n_values} values, got {len(values)}"
    return values


def plot_temperature_slices(case_dir: Path, time: str = "100", output: Path | None = None) -> None:
    """Plot temperature contours for the 18650 thermal case.

    The mesh is a structured hex block (20 x 40 x 20).
    Cell ordering follows i-j-k lexicographic order.
    """
    nx, ny, nz = 20, 40, 20

    # Read temperature field
    T = read_openfoam_field(case_dir, "T", time)
    T = T.reshape((nx, ny, nz), order="F")

    # Mesh dimensions
    r_can = 9.0e-3  # m
    h = 65.0e-3  # m
    x = np.linspace(0, r_can, nx)
    y = np.linspace(0, h, ny)
    z = np.linspace(0, r_can, nz)

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

    # --- Slice 1: X-Z plane at mid-height (y = h/2) ---
    ax = axes[0]
    iy = ny // 2
    Xz, Zx = np.meshgrid(x * 1e3, z * 1e3)  # convert to mm
    T_slice = T[:, iy, :].T
    contour = ax.contourf(Xz, Zx, T_slice, levels=20, cmap="hot")
    ax.set_aspect("equal")
    ax.set_xlabel("r (mm)")
    ax.set_ylabel("z (mm)")
    ax.set_title(f"T at mid-height (y = {y[iy]*1e3:.1f} mm)\nT_avg = {T_slice.mean():.3f} K")
    plt.colorbar(contour, ax=ax, label="T (K)")

    # --- Slice 2: X-Y plane at z = 0 (symmetry plane) ---
    ax = axes[1]
    iz = 0
    Xy, Yx = np.meshgrid(x * 1e3, y * 1e3)
    T_slice = T[:, :, iz].T
    contour = ax.contourf(Xy, Yx, T_slice, levels=20, cmap="hot")
    ax.set_aspect("equal")
    ax.set_xlabel("r (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"T at symmetry plane (z = 0)\nT_max = {T_slice.max():.3f} K")
    plt.colorbar(contour, ax=ax, label="T (K)")

    # --- Slice 3: Y-Z plane at max radius (x = r_can) ---
    ax = axes[2]
    ix = nx - 1
    Yz, Zy = np.meshgrid(y * 1e3, z * 1e3)
    T_slice = T[ix, :, :].T
    contour = ax.contourf(Yz, Zy, T_slice, levels=20, cmap="hot")
    ax.set_aspect("equal")
    ax.set_xlabel("y (mm)")
    ax.set_ylabel("z (mm)")
    ax.set_title(f"T at can surface (r = {x[ix]*1e3:.1f} mm)\nT_min = {T_slice.min():.3f} K")
    plt.colorbar(contour, ax=ax, label="T (K)")

    fig.suptitle(f"OpenFOAM Temperature Field — t = {time} s", fontsize=14, fontweight="bold")
    plt.tight_layout()

    if output is None:
        output = case_dir / f"temperature_t{time}.png"
    fig.savefig(output, dpi=200, bbox_inches="tight")
    print(f"Saved: {output}")
    plt.close(fig)


if __name__ == "__main__":
    case_dir = Path("data/raw/test_thermal/openfoam")
    plot_temperature_slices(case_dir, time="100")
