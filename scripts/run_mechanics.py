#!/usr/bin/env python3
"""Standalone script to generate MOOSE mechanical input deck."""

import argparse
from pathlib import Path

from cellpredict.mechanics.moose_input import generate_moose_input
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate MOOSE mechanical input")
    parser.add_argument("--output", type=str, default="data/moose/mechanics.i")
    parser.add_argument("--pressure", type=float, default=1e6)
    parser.add_argument("--temp-rise", type=float, default=50.0)
    parser.add_argument("--end-time", type=float, default=3600.0)
    args = parser.parse_args()

    output = Path(args.output)
    generate_moose_input(
        output_path=output,
        pressure=args.pressure,
        temp_rise=args.temp_rise,
        end_time=args.end_time,
    )
    logger.info("MOOSE input written to %s", output)


if __name__ == "__main__":
    main()
