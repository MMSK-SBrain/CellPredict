"""Neural surrogate for electrochemistry trajectories."""

from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from cellpredict.ml.dataset import ElectrochemDataset
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()


class TrajectoryMLP(nn.Module):
    """Simple MLP for predicting voltage/temperature trajectories."""

    def __init__(
        self,
        input_dim: int = 4,
        hidden_dim: int = 128,
        output_dim: int = 2,
        seq_length: int = 100,
    ) -> None:
        super().__init__()
        self.seq_length = seq_length
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, output_dim * seq_length),
        )
        self.output_dim = output_dim

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Forward pass.

        Args:
            x: Input parameters (B, input_dim).

        Returns:
            Predicted trajectories (B, seq_length, output_dim).
        """
        batch_size = x.shape[0]
        out = self.net(x)
        out = out.view(batch_size, self.seq_length, self.output_dim)
        return out


def train_nn_echem(
    data_dir: Path,
    output_dir: Path,
    epochs: int = 200,
    batch_size: int = 32,
    lr: float = 1e-3,
    seq_length: int = 100,
) -> Path:
    """Train NN-EChem on PyBaMM trajectory data.

    Args:
        data_dir: Directory containing HDF5 electrochemistry outputs.
        output_dir: Directory to save model checkpoints.
        epochs: Number of training epochs.
        batch_size: Batch size.
        lr: Learning rate.
        seq_length: Number of time steps in interpolated trajectory.

    Returns:
        Path to the saved model checkpoint.
    """
    data_dir = Path(data_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Find all HDF5 files
    h5_files = list(data_dir.rglob("*.h5"))
    if len(h5_files) < 5:
        raise ValueError(f"Need at least 5 HDF5 files in {data_dir}, found {len(h5_files)}")

    logger.info("Found %d HDF5 files for training", len(h5_files))

    # Split train/val
    np.random.shuffle(h5_files)
    split = int(0.8 * len(h5_files))
    train_files = h5_files[:split]
    val_files = h5_files[split:]

    train_ds = ElectrochemDataset(train_files, seq_length=seq_length)
    val_ds = ElectrochemDataset(val_files, seq_length=seq_length)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    # Model: inputs are c_rate, ambient_temp, initial_soc, parameter_set_id
    # For MVP, we simplify: just predict from a latent parameter vector
    # Here we use a dummy input (all zeros) and treat it as an autoencoder-like task
    # In practice, you'd condition on the actual simulation parameters
    model = TrajectoryMLP(input_dim=4, hidden_dim=128, output_dim=2, seq_length=seq_length)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.MSELoss()

    best_val_loss = float("inf")
    checkpoint_path = output_dir / "nn_echem_best.pt"

    for epoch in range(epochs):
        model.train()
        train_loss = 0.0
        for batch in train_loader:
            # Dummy input for MVP - in full version, this would be simulation params
            x = torch.zeros(batch["voltage"].shape[0], 4)
            pred = model(x)

            # Targets: voltage and temperature trajectories
            target_v = batch["voltage"].unsqueeze(-1)
            target_t = batch["temperature"].unsqueeze(-1)
            target = torch.cat([target_v, target_t], dim=-1)

            loss = criterion(pred, target)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            train_loss += loss.item()

        train_loss /= len(train_loader)

        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for batch in val_loader:
                x = torch.zeros(batch["voltage"].shape[0], 4)
                pred = model(x)
                target_v = batch["voltage"].unsqueeze(-1)
                target_t = batch["temperature"].unsqueeze(-1)
                target = torch.cat([target_v, target_t], dim=-1)
                loss = criterion(pred, target)
                val_loss += loss.item()
        val_loss /= len(val_loader)

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            torch.save(model.state_dict(), checkpoint_path)

        if (epoch + 1) % 20 == 0:
            logger.info(
                "Epoch %d/%d - train_loss=%.6f, val_loss=%.6f",
                epoch + 1,
                epochs,
                train_loss,
                val_loss,
            )

    logger.info("Training complete. Best val_loss=%.6f. Model saved to %s", best_val_loss, checkpoint_path)
    return checkpoint_path
