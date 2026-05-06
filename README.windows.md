# CellPredict on Windows

Native Windows setup — no WSL required. Docker Desktop runs the Linux containers
(OpenFOAM, MOOSE, Gmsh, preCICE) via its own internal VM; you interact only with
PowerShell.

## Prerequisites

Install once (Admin PowerShell):

```powershell
winget install --id Git.Git           -e
winget install --id Python.Python.3.11 -e
winget install --id astral-sh.uv      -e
winget install --id Docker.DockerDesktop -e
```

Then:

1. Reboot if Docker Desktop asks.
2. Launch **Docker Desktop** and wait for the whale icon to go steady (green).
3. Open a new PowerShell so the freshly installed tools are on `PATH`.

Verify:

```powershell
git --version
python --version    # 3.11+
uv --version
docker version      # both Client and Server should respond
```

### Recommended Windows tweaks

```powershell
# Avoid CRLF surprises in OpenFOAM/MOOSE input dictionaries
git config --global core.autocrlf input

# Enable long path support (OpenFOAM cases create deep trees)
# Run once in Admin PowerShell:
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" `
                 -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force | Out-Null
```

## Clone and set up

```powershell
git clone <your-repo-url> C:\Dev\CellPredict
cd C:\Dev\CellPredict

# If PowerShell blocks the script, allow local scripts for this session:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

.\scripts\setup_env.ps1
```

The script will:

- check that `docker`, `uv`, `python` are present and Docker is running
- create `data\` subdirectories
- build the four Docker images (`cellpredict-openfoam`, `cellpredict-moose`,
  `cellpredict-gmsh`, `cellpredict-precice`)
- run `uv sync --extra dev` to create `.venv` with all Python deps

First run is slow — MOOSE and OpenFOAM images are multi-GB.

## Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

If activation is blocked, either run the `Set-ExecutionPolicy` line above or use:

```powershell
.\.venv\Scripts\activate.bat   # works from cmd.exe and PowerShell
```

## Run the pipeline

```powershell
# Electrochemistry (PyBaMM LFP model) — pure Python, no Docker
python scripts\run_electrochem.py --scenario normal_cycling --c-rate 1.0

# Geometry & meshing (uses Gmsh container)
python scripts\run_meshing.py --resolution medium

# Thermal (OpenFOAM container)
python scripts\run_thermal.py --scenario oven_test --ambient-temp 150

# Mechanical (MOOSE container)
python scripts\run_mechanics.py --scenario oven_test

# Full pipeline
python scripts\run_pipeline.py --scenario oven_test --config configs\oven_test.yaml
```

Run tests:

```powershell
pytest
```

## Troubleshooting

**`scripts\setup_env.ps1 cannot be loaded because running scripts is disabled`**
Run the `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` line above,
or invoke as `powershell -ExecutionPolicy Bypass -File .\scripts\setup_env.ps1`.

**`error during connect: ... docker_engine: The system cannot find the file specified`**
Docker Desktop isn't running. Start it and wait for the icon to settle.

**Slow Docker bind-mount I/O**
Keep the repo on a local NTFS drive (e.g. `C:\Dev\CellPredict`). Avoid network
shares and OneDrive-synced folders for simulation case directories.

**MOOSE pull fails behind a proxy**
The setup script falls back to building from `docker\moose-mechanical\Dockerfile`,
which is slower but offline-friendly once base layers are cached.

**Path errors in a runner script referencing `/tmp/...`**
A few helper scripts use POSIX-style scratch paths. If you hit one, override with
`--output-dir` (where supported) or set `TMPDIR` / use a `C:\temp\...` argument.

## What differs from the macOS/Linux setup

| Step | macOS/Linux | Windows |
|---|---|---|
| Setup script | `./scripts/setup_env.sh` | `.\scripts\setup_env.ps1` |
| venv activation | `source .venv/bin/activate` | `.\.venv\Scripts\Activate.ps1` |
| Docker backend | native daemon | Docker Desktop (Hyper-V/WSL2 internal) |
| Path separators in CLI args | `/` | `\` (forward slashes also work in most cases) |

Everything else — the Python code, Docker images, configs, and case
files — is identical.
