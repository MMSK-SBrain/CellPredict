#!/usr/bin/env python3
"""Standalone script to generate and run OpenFOAM thermal case."""

import argparse
from pathlib import Path

from cellpredict.thermal.openfoam_case import generate_thermal_case, run_openfoam_case
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OpenFOAM thermal case")
    parser.add_argument("--case-dir", type=str, required=True)
    parser.add_argument("--ambient-temp", type=float, default=298.15)
    parser.add_argument("--end-time", type=float, default=3600.0)
    parser.add_argument("--delta-t", type=float, default=1.0)
    parser.add_argument("--heat-source", type=float, default=None)
    args = parser.parse_args()

    case_dir = Path(args.case_dir)
    generate_thermal_case(
        case_dir=case_dir,
        ambient_temp=args.ambient_temp,
        end_time=args.end_time,
        delta_t=args.delta_t,
        heat_source_w_per_m3=args.heat_source,
    )
    logger.info("OpenFOAM case generated in %s", case_dir)
    logger.info("Next step: copy mesh into %s/constant/polyMesh and run blockMesh", case_dir)


if __name__ == "__main__":
    main()
