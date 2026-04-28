#!/usr/bin/env python3
"""Standalone script to run PyBaMM electrochemistry model."""

import argparse
from pathlib import Path

from cellpredict.electrochem.model import LFPCellModel
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PyBaMM LFP model")
    parser.add_argument("--scenario", choices=["normal_cycling", "oven_test"], required=True)
    parser.add_argument("--c-rate", type=float, default=1.0)
    parser.add_argument("--initial-soc", type=float, default=0.5)
    parser.add_argument("--ambient-temp", type=float, default=25.0)
    parser.add_argument("--output", type=str, default="data/raw/electrochem_run.h5")
    args = parser.parse_args()

    model = LFPCellModel(
        parameter_set="Prada2013",
        ambient_temperature=args.ambient_temp,
        thermal_model="lumped",
        sei_model=True,
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.scenario == "normal_cycling":
        logger.info("Running normal cycling at %sC, SOC0=%s", args.c_rate, args.initial_soc)
        results = model.run_normal_cycling(
            c_rate=args.c_rate,
            initial_soc=args.initial_soc,
            save_path=output_path,
        )
    else:
        logger.info("Running oven test at SOC0=%s", args.initial_soc)
        results = model.run_oven_test(
            initial_soc=args.initial_soc,
            save_path=output_path,
        )

    logger.info("Done. Output saved to %s", output_path)
    logger.info("Final voltage: %.3f V, Max T: %.2f K", results["voltage"][-1], results["temperature_avg"].max())


if __name__ == "__main__":
    main()
