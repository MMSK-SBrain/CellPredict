#!/usr/bin/env python3
"""Generate parameter sweep dataset for surrogate training."""

import argparse
from pathlib import Path

import numpy as np

from cellpredict.electrochem.model import LFPCellModel
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate electrochemistry sweep")
    parser.add_argument("--n-runs", type=int, default=50)
    parser.add_argument("--output-dir", type=str, default="data/raw/normal_cycling")
    parser.add_argument("--scenario", choices=["normal_cycling", "oven_test"], default="normal_cycling")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Latin Hypercube Sampling for parameters
    np.random.seed(42)
    c_rates = np.random.uniform(0.3, 2.0, args.n_runs)
    ambient_temps = np.random.uniform(15.0, 45.0, args.n_runs)
    initial_socs = np.random.uniform(0.1, 0.9, args.n_runs)

    for i in range(args.n_runs):
        model = LFPCellModel(ambient_temperature=ambient_temps[i])
        output = output_dir / f"run_{i:04d}.h5"

        try:
            if args.scenario == "normal_cycling":
                model.run_normal_cycling(
                    c_rate=c_rates[i],
                    initial_soc=initial_socs[i],
                    save_path=output,
                )
            else:
                model.run_oven_test(
                    initial_soc=initial_socs[i],
                    ambient_temp_end=ambient_temps[i] + 100,
                    save_path=output,
                )
            logger.info("Run %d/%d complete: %s", i + 1, args.n_runs, output)
        except Exception as e:
            logger.error("Run %d failed: %s", i, e)

    logger.info("Sweep complete. Files in %s", output_dir)


if __name__ == "__main__":
    main()
