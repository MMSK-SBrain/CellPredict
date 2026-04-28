#!/usr/bin/env python3
"""Train neural surrogates on simulation data."""

import argparse
from pathlib import Path

from cellpredict.ml.nn_echem import train_nn_echem
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


def main() -> None:
    parser = argparse.ArgumentParser(description="Train NN-EChem surrogate")
    parser.add_argument("--data-dir", type=str, default="data/raw/normal_cycling")
    parser.add_argument("--output-dir", type=str, default="data/processed")
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    checkpoint = train_nn_echem(
        data_dir=Path(args.data_dir),
        output_dir=Path(args.output_dir),
        epochs=args.epochs,
        batch_size=args.batch_size,
    )
    logger.info("Model saved to %s", checkpoint)


if __name__ == "__main__":
    main()
