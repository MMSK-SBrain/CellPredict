"""Dataset conversion and loading utilities for surrogate training."""

from pathlib import Path

import h5py
import numpy as np
import torch
from torch.utils.data import Dataset


class ElectrochemDataset(Dataset):
    """PyTorch Dataset for electrochemistry trajectories."""

    def __init__(self, h5_files: list[Path], seq_length: int = 100):
        self.samples: list[dict[str, np.ndarray]] = []
        for h5_file in h5_files:
            with h5py.File(h5_file, "r") as f:
                if "trajectories" not in f:
                    continue
                grp = f["trajectories"]
                time = grp["time"][()]
                voltage = grp["voltage"][()]
                temp = grp["temperature_avg"][()]
                # Normalize time to [0, 1]
                t_norm = time / time[-1] if time[-1] > 0 else time
                self.samples.append({
                    "time": t_norm.astype(np.float32),
                    "voltage": voltage.astype(np.float32),
                    "temperature": temp.astype(np.float32),
                })
        self.seq_length = seq_length

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> dict[str, torch.Tensor]:
        s = self.samples[idx]
        # Interpolate to fixed sequence length
        t_new = np.linspace(0, 1, self.seq_length)
        v_interp = np.interp(t_new, s["time"], s["voltage"])
        T_interp = np.interp(t_new, s["time"], s["temperature"])
        return {
            "time": torch.from_numpy(t_new).float(),
            "voltage": torch.from_numpy(v_interp).float(),
            "temperature": torch.from_numpy(T_interp).float(),
        }
