#!/usr/bin/env python3
"""Generate validation plots for the MVP."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from cellpredict.electrochem.model import LFPCellModel
from cellpredict.geometry.mesh_generator import generate_18650_mesh

FIG_DIR = Path(__file__).parent.parent / "figures"
FIG_DIR.mkdir(exist_ok=True)


def plot_discharge_curves() -> Path:
    """Figure 1: LFP discharge curves at multiple C-rates."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    colors = ["#1f77b4", "#ff7f0e", "#2ca02c"]

    for idx, cr in enumerate([0.5, 1.0, 2.0]):
        model = LFPCellModel(ambient_temperature=25.0)
        res = model.run_normal_cycling(c_rate=cr, initial_soc=0.5)

        # Discharge portion only
        mask = res["current"] < 0
        q = np.cumsum(np.abs(res["current"][mask])) * np.gradient(res["time"][mask])
        if q[-1] > 0:
            q = q / q[-1] * 100  # % SOC discharged

        axes[0].plot(q, res["voltage"][mask], label=f"{cr}C", color=colors[idx], linewidth=2)
        axes[1].plot(
            res["time"],
            res["temperature_avg"] - 273.15,
            label=f"{cr}C",
            color=colors[idx],
            linewidth=2,
        )

    axes[0].set_xlabel("Discharged Capacity (%)", fontsize=11)
    axes[0].set_ylabel("Voltage (V)", fontsize=11)
    axes[0].set_title("LFP Discharge Curves @ 25°C", fontsize=12, fontweight="bold")
    axes[0].legend(title="C-rate")
    axes[0].grid(True, alpha=0.3)
    axes[0].set_xlim(0, 100)
    axes[0].set_ylim(2.0, 3.65)

    axes[1].set_xlabel("Time (s)", fontsize=11)
    axes[1].set_ylabel("Temperature (°C)", fontsize=11)
    axes[1].set_title("Cell Temperature During Cycling", fontsize=12, fontweight="bold")
    axes[1].legend(title="C-rate")
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "01_discharge_curves.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_oven_test() -> Path:
    """Figure 2: Oven test temperature evolution."""
    fig, ax = plt.subplots(figsize=(8, 4.5))

    for ambient_end in [100.0, 150.0, 200.0]:
        model = LFPCellModel(ambient_temperature=25.0)
        res = model.run_oven_test(initial_soc=1.0, ambient_temp_end=ambient_end)
        ax.plot(
            res["time"],
            res["temperature_avg"] - 273.15,
            label=f"Oven {ambient_end:.0f}°C",
            linewidth=2,
        )

    ax.set_xlabel("Time (s)", fontsize=11)
    ax.set_ylabel("Cell Temperature (°C)", fontsize=11)
    ax.set_title("Oven Test: LFP Cell Thermal Response", fontsize=12, fontweight="bold")
    ax.legend(title="Oven setpoint")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    out = FIG_DIR / "02_oven_test.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_heat_generation() -> Path:
    """Figure 3: Heat generation rate during 1C discharge."""
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)

    model = LFPCellModel(ambient_temperature=25.0)
    res = model.run_normal_cycling(c_rate=1.0, initial_soc=0.5)

    # Top: current profile
    axes[0].plot(res["time"], res["current"], color="#d62728", linewidth=1.5)
    axes[0].axhline(0, color="k", linestyle="--", alpha=0.3)
    axes[0].set_ylabel("Current (A)", fontsize=11)
    axes[0].set_title("1C Charge/Discharge Profile & Heat Generation", fontsize=12, fontweight="bold")
    axes[0].grid(True, alpha=0.3)

    # Bottom: heat generation
    axes[1].plot(res["time"], res["heat_generation"], color="#ff7f0e", linewidth=1.5)
    axes[1].set_xlabel("Time (s)", fontsize=11)
    axes[1].set_ylabel("Heat Gen. (W/m³)", fontsize=11)
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    out = FIG_DIR / "03_heat_generation.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_temp_rise_vs_crate() -> Path:
    """Figure 4: Max temperature rise vs C-rate."""
    fig, ax = plt.subplots(figsize=(7, 4.5))

    c_rates = np.linspace(0.2, 1.5, 8)
    max_temps = []

    for cr in c_rates:
        model = LFPCellModel(ambient_temperature=25.0)
        try:
            res = model.run_normal_cycling(c_rate=cr, initial_soc=0.5)
            max_temps.append(res["temperature_avg"].max() - 273.15)
        except Exception:
            max_temps.append(np.nan)

    ax.plot(c_rates, max_temps, "o-", color="#9467bd", linewidth=2, markersize=6)
    ax.set_xlabel("C-rate", fontsize=11)
    ax.set_ylabel("Max Cell Temperature (°C)", fontsize=11)
    ax.set_title("LFP Thermal Response vs C-rate @ 25°C", fontsize=12, fontweight="bold")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    out = FIG_DIR / "04_temp_vs_crate.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def plot_mesh_info() -> Path:
    """Figure 5: Mesh resolution comparison (text-based info)."""
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.axis("off")

    rows = []
    for res in ["coarse", "medium", "fine"]:
        msh = generate_18650_mesh(
            output_path=Path("/tmp/mesh_check") / res,
            resolution=res,
            dim=2,
        )
        size_kb = msh.stat().st_size / 1024
        rows.append([res.capitalize(), f"{size_kb:.1f} KB", "2D axisymmetric", "Hex + Tet air"])

    table = ax.table(
        cellText=rows,
        colLabels=["Resolution", "File Size", "Dimension", "Element Types"],
        loc="center",
        cellLoc="center",
        colColours=["#e0e0e0"] * 4,
    )
    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1.2, 1.8)
    ax.set_title("18650 Mesh Configurations", fontsize=12, fontweight="bold", pad=20)
    fig.tight_layout()
    out = FIG_DIR / "05_mesh_table.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    print("Generating validation plots...")
    files = [
        plot_discharge_curves(),
        plot_oven_test(),
        plot_heat_generation(),
        plot_temp_rise_vs_crate(),
        plot_mesh_info(),
    ]
    for f in files:
        print(f"  → {f}")
    print(f"\nAll plots saved to {FIG_DIR}")


if __name__ == "__main__":
    main()
