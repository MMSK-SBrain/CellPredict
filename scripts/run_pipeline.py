#!/usr/bin/env python3
"""End-to-end pipeline runner."""

import argparse
from pathlib import Path

from cellpredict.coupling.pipeline import SimulationPipeline
from cellpredict.utils.config import ScenarioConfig
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full simulation pipeline")
    parser.add_argument("--scenario", choices=["normal_cycling", "oven_test"], required=True)
    parser.add_argument("--name", type=str, default="default_run")
    parser.add_argument("--output-dir", type=str, default="data/raw")
    parser.add_argument("--c-rate", type=float, default=1.0)
    parser.add_argument("--ambient-temp", type=float, default=25.0)
    parser.add_argument("--initial-soc", type=float, default=0.5)
    args = parser.parse_args()

    config = ScenarioConfig(
        name=args.name,
        scenario_type=args.scenario,
        output_dir=Path(args.output_dir),
    )
    config.electrochem.c_rate = args.c_rate
    config.electrochem.ambient_temperature = args.ambient_temp
    config.electrochem.initial_soc = args.initial_soc

    pipeline = SimulationPipeline(config)
    outputs = pipeline.run()

    print("\n=== Pipeline Complete ===")
    for key, path in outputs.items():
        print(f"  {key}: {path}")


if __name__ == "__main__":
    main()
