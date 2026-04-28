"""Plot MOOSE mechanical simulation results."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def plot_mechanics_results(case_dir: Path, output: Path | None = None) -> None:
    """Plot displacement and temperature trajectories from MOOSE CSV."""
    csv_file = case_dir / "mechanics_out.csv"
    if not csv_file.exists():
        raise FileNotFoundError(f"CSV not found: {csv_file}")

    import csv
    times, disps, temps = [], [], []
    with open(csv_file) as f:
        reader = csv.DictReader(f)
        for row in reader:
            times.append(float(row["time"]))
            disps.append(float(row["max_disp"]))
            temps.append(float(row["avg_temp"]))

    times = np.array(times)
    disps = np.array(disps) * 1e3  # convert to mm
    temps = np.array(temps)

    # Fix MOOSE t=0 artifact where AuxKernel hasn't evaluated yet
    if temps[0] < 200:
        temps[0] = 298.15

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    # Displacement
    ax = axes[0]
    ax.plot(times, disps, "b-o", markersize=4, linewidth=1.5)
    ax.axhline(y=1.0, color="r", linestyle="--", label="Vent trigger threshold (1 mm)")
    ax.fill_between(times, disps, alpha=0.2)
    ax.set_xlabel("Time (s)", fontsize=11)
    ax.set_ylabel("Radial displacement (mm)", fontsize=11)
    ax.set_title("Can radial expansion vs time", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.3)

    # Temperature
    ax = axes[1]
    ax.plot(times, temps - 273.15, "r-s", markersize=4, linewidth=1.5)
    ax.fill_between(times, temps - 273.15, alpha=0.2, color="red")
    ax.set_xlabel("Time (s)", fontsize=11)
    ax.set_ylabel("Temperature (°C)", fontsize=11)
    ax.set_title("Average can temperature vs time", fontsize=12, fontweight="bold")
    ax.grid(True, alpha=0.3)

    fig.suptitle(
        f"MOOSE Thermo-Mechanical Response — p = 350 kPa, ΔT = {temps[-1] - temps[0]:.2f} K",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout()

    if output is None:
        output = case_dir / "mechanics_response.png"
    fig.savefig(output, dpi=200, bbox_inches="tight")
    print(f"Saved: {output}")
    plt.close(fig)


if __name__ == "__main__":
    plot_mechanics_results(Path("data/raw/test_thermal/moose"))
