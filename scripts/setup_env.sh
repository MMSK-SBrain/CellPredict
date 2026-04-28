#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "=== CellPredict Environment Setup ==="

# Check prerequisites
check_cmd() {
    if ! command -v "$1" &> /dev/null; then
        echo "ERROR: $1 is not installed. Please install it first."
        exit 1
    fi
    echo "✓ $1 found"
}

check_cmd docker
check_cmd uv
check_cmd python3

# Create data directories
echo ""
echo "Creating data directories..."
mkdir -p "${PROJECT_ROOT}/data/raw/normal_cycling"
mkdir -p "${PROJECT_ROOT}/data/raw/oven_test"
mkdir -p "${PROJECT_ROOT}/data/raw/external_short"
mkdir -p "${PROJECT_ROOT}/data/raw/overcharge"
mkdir -p "${PROJECT_ROOT}/data/raw/internal_short"
mkdir -p "${PROJECT_ROOT}/data/processed"
mkdir -p "${PROJECT_ROOT}/data/params"
mkdir -p "${PROJECT_ROOT}/data/meshes"
echo "✓ Data directories ready"

# Build Docker images
echo ""
echo "Building Docker images..."

cd "${PROJECT_ROOT}/docker/openfoam-cht"
docker build -t cellpredict-openfoam:latest .
echo "✓ cellpredict-openfoam built"

cd "${PROJECT_ROOT}/docker/moose-mechanical"
# MOOSE image can be large; pull if available, otherwise build
if ! docker pull idaholab/moose:latest 2>/dev/null; then
    echo "WARNING: Could not pull idaholab/moose:latest. Building from Dockerfile..."
    docker build -t cellpredict-moose:latest .
else
    docker tag idaholab/moose:latest cellpredict-moose:latest
fi
echo "✓ cellpredict-moose ready"

cd "${PROJECT_ROOT}/docker/gmsh-mesher"
docker build -t cellpredict-gmsh:latest .
echo "✓ cellpredict-gmsh built"

cd "${PROJECT_ROOT}/docker/precice-coupler"
docker build -t cellpredict-precice:latest .
echo "✓ cellpredict-precice built (Phase 1B)"

# Install Python dependencies
echo ""
echo "Installing Python dependencies with uv..."
cd "${PROJECT_ROOT}"
uv sync --extra dev
echo "✓ Python environment ready"

echo ""
echo "=== Setup Complete ==="
echo "Activate the environment: source ${PROJECT_ROOT}/.venv/bin/activate"
echo "Run tests: pytest"
echo "Run electrochem: python scripts/run_electrochem.py --help"
