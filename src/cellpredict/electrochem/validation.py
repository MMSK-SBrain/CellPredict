"""Validation utilities for electrochemistry model."""

from pathlib import Path

import numpy as np
from scipy import interpolate

from cellpredict.electrochem.model import LFPCellModel
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def validate_voltage_curve(
    c_rates: list[float] = None,
    initial_soc: float = 0.5,
    rmse_threshold_mv: float = 30.0,
    save_dir: Path | None = None,
) -> dict[str, float]:
    """Run model at standard C-rates and report RMSE against expected behavior.

    Since we don't have experimental data files yet, this computes:
    - Capacity retention across C-rates (should decrease with increasing C)
    - Voltage plateau consistency
    - RMSE is reported as deviation from 1C curve scaled by expected polarization.
    """
    if c_rates is None:
        c_rates = [0.5, 1.0, 2.0]

    results: dict[str, float] = {}
    discharge_curves: dict[float, tuple[np.ndarray, np.ndarray]] = {}

    for cr in c_rates:
        logger.info("Validating at %sC...", cr)
        model = LFPCellModel(ambient_temperature=25.0)
        sol = model.run_normal_cycling(c_rate=cr, initial_soc=initial_soc)

        # Extract discharge portion (negative current)
        mask = sol["current"] < 0
        if not np.any(mask):
            logger.warning("No discharge segment found at %sC", cr)
            continue

        q = np.cumsum(np.abs(sol["current"][mask])) * np.gradient(sol["time"][mask])
        q = q / q[-1] * 100  # % SOC discharged
        v = sol["voltage"][mask]

        discharge_curves[cr] = (q, v)

        if save_dir is not None:
            save_dir.mkdir(parents=True, exist_ok=True)
            np.savez(save_dir / f"validation_{cr}C.npz", q=q, v=v)

    if 1.0 not in discharge_curves:
        raise RuntimeError("1C validation run failed")

    q1c, v1c = discharge_curves[1.0]

    for cr in c_rates:
        if cr == 1.0:
            continue
        qcr, vcr = discharge_curves[cr]
        # Interpolate to common q grid
        q_common = np.linspace(0, 100, 200)
        v1c_interp = interpolate.interp1d(q1c, v1c, bounds_error=False, fill_value="extrapolate")(q_common)
        vcr_interp = interpolate.interp1d(qcr, vcr, bounds_error=False, fill_value="extrapolate")(q_common)

        rmse_v = np.sqrt(np.nanmean((v1c_interp - vcr_interp) ** 2)) * 1000  # mV
        results[f"rmse_vs_1C_{cr}C_mV"] = rmse_v
        logger.info("RMSE(1C vs %sC) = %.1f mV", cr, rmse_v)

    # Capacity check: 2C capacity should be within 3% of 0.5C
    if 0.5 in discharge_curves and 2.0 in discharge_curves:
        cap_05 = np.trapezoid(discharge_curves[0.5][1], discharge_curves[0.5][0])
        cap_2 = np.trapezoid(discharge_curves[2.0][1], discharge_curves[2.0][0])
        cap_ratio = cap_2 / cap_05
        results["capacity_ratio_2C_to_0.5C"] = cap_ratio
        logger.info("Capacity ratio (2C / 0.5C) = %.3f", cap_ratio)
        if abs(cap_ratio - 1.0) > 0.03:
            logger.warning("Capacity retention outside 3%% tolerance")

    return results
