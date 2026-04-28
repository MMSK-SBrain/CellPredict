"""Command-line interface for CellPredict."""

import argparse
import sys
from pathlib import Path

from cellpredict.coupling.pipeline import SimulationPipeline
from cellpredict.electrochem.validation import validate_voltage_curve
from cellpredict.geometry.mesh_generator import generate_18650_mesh
from cellpredict.utils.config import ScenarioConfig
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def cmd_validate(args: argparse.Namespace) -> int:
    """Run electrochemistry validation."""
    results = validate_voltage_curve(
        c_rates=args.c_rates,
        save_dir=Path(args.output_dir) if args.output_dir else None,
    )
    print("\nValidation Results:")
    for key, value in results.items():
        print(f"  {key}: {value:.3f}")
    return 0


def cmd_mesh(args: argparse.Namespace) -> int:
    """Generate 18650 mesh."""
    msh = generate_18650_mesh(
        output_path=Path(args.output),
        resolution=args.resolution,
        include_air=args.include_air,
        dim=args.dim,
    )
    print(f"Mesh written to: {msh}")
    return 0


def cmd_pipeline(args: argparse.Namespace) -> int:
    """Run full simulation pipeline."""
    config = ScenarioConfig(
        name=args.name,
        scenario_type=args.scenario,
        output_dir=Path(args.output_dir),
    )
    pipeline = SimulationPipeline(config)
    outputs = pipeline.run()
    print("\nPipeline outputs:")
    for key, path in outputs.items():
        print(f"  {key}: {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cellpredict")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # validate
    p_validate = subparsers.add_parser("validate", help="Validate electrochemistry model")
    p_validate.add_argument("--c-rates", type=float, nargs="+", default=[0.5, 1.0, 2.0])
    p_validate.add_argument("--output-dir", type=str, default="data/validation")
    p_validate.set_defaults(func=cmd_validate)

    # mesh
    p_mesh = subparsers.add_parser("mesh", help="Generate 18650 mesh")
    p_mesh.add_argument("--output", type=str, default="data/meshes")
    p_mesh.add_argument("--resolution", choices=["coarse", "medium", "fine"], default="medium")
    p_mesh.add_argument("--include-air", action="store_true", default=True)
    p_mesh.add_argument("--dim", type=int, choices=[2, 3], default=2)
    p_mesh.set_defaults(func=cmd_mesh)

    # pipeline
    p_pipe = subparsers.add_parser("pipeline", help="Run simulation pipeline")
    p_pipe.add_argument("--scenario", choices=["normal_cycling", "oven_test"], required=True)
    p_pipe.add_argument("--name", type=str, default="default_run")
    p_pipe.add_argument("--output-dir", type=str, default="data/raw")
    p_pipe.set_defaults(func=cmd_pipeline)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
