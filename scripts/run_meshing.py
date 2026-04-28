#!/usr/bin/env python3
"""Standalone script to generate 18650 mesh."""

import argparse
from pathlib import Path

from cellpredict.geometry.mesh_generator import generate_18650_mesh
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 18650 mesh")
    parser.add_argument("--output", type=str, default="data/meshes")
    parser.add_argument("--resolution", choices=["coarse", "medium", "fine"], default="medium")
    parser.add_argument("--include-air", action="store_true", default=True)
    parser.add_argument("--dim", type=int, choices=[2, 3], default=2)
    args = parser.parse_args()

    msh_path = generate_18650_mesh(
        output_path=Path(args.output),
        resolution=args.resolution,
        include_air=args.include_air,
        dim=args.dim,
    )
    print(f"Mesh generated: {msh_path}")


if __name__ == "__main__":
    main()
