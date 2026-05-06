# CellPredict Windows setup script
# Mirrors scripts/setup_env.sh for native Windows (PowerShell 5.1+ / 7+).
# Requires: Docker Desktop, uv, Python 3.11+, git — all on PATH.

$ErrorActionPreference = "Stop"

$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")

Write-Host "=== CellPredict Environment Setup (Windows) ==="

function Test-Cmd($name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        Write-Error "$name is not installed or not on PATH. Please install it first."
        exit 1
    }
    Write-Host "OK  $name found"
}

Test-Cmd docker
Test-Cmd uv
Test-Cmd python

# Verify Docker daemon is reachable
try {
    docker info *> $null
    if ($LASTEXITCODE -ne 0) { throw "docker info failed" }
    Write-Host "OK  Docker daemon reachable"
} catch {
    Write-Error "Docker is installed but the daemon is not running. Start Docker Desktop and retry."
    exit 1
}

# Create data directories
Write-Host ""
Write-Host "Creating data directories..."
$dirs = @(
    "data\raw\normal_cycling",
    "data\raw\oven_test",
    "data\raw\external_short",
    "data\raw\overcharge",
    "data\raw\internal_short",
    "data\processed",
    "data\params",
    "data\meshes"
)
foreach ($d in $dirs) {
    New-Item -ItemType Directory -Force -Path (Join-Path $ProjectRoot $d) | Out-Null
}
Write-Host "OK  Data directories ready"

# Build Docker images
Write-Host ""
Write-Host "Building Docker images (this can take a while on first run)..."

function Build-Image($contextRel, $tag) {
    $ctx = Join-Path $ProjectRoot $contextRel
    Push-Location $ctx
    try {
        docker build -t $tag .
        if ($LASTEXITCODE -ne 0) { throw "docker build failed for $tag" }
        Write-Host "OK  $tag built"
    } finally {
        Pop-Location
    }
}

Build-Image "docker\openfoam-cht" "cellpredict-openfoam:latest"

# MOOSE: try pulling the official image first; fall back to local build
Push-Location (Join-Path $ProjectRoot "docker\moose-mechanical")
try {
    docker pull idaholab/moose:latest
    if ($LASTEXITCODE -eq 0) {
        docker tag idaholab/moose:latest cellpredict-moose:latest
        Write-Host "OK  cellpredict-moose tagged from idaholab/moose:latest"
    } else {
        Write-Warning "Could not pull idaholab/moose:latest. Building from Dockerfile..."
        docker build -t cellpredict-moose:latest .
        if ($LASTEXITCODE -ne 0) { throw "docker build failed for cellpredict-moose" }
        Write-Host "OK  cellpredict-moose built"
    }
} finally {
    Pop-Location
}

Build-Image "docker\gmsh-mesher"     "cellpredict-gmsh:latest"
Build-Image "docker\precice-coupler" "cellpredict-precice:latest"

# Install Python dependencies
Write-Host ""
Write-Host "Installing Python dependencies with uv..."
Push-Location $ProjectRoot
try {
    uv sync --extra dev
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }
    Write-Host "OK  Python environment ready"
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "=== Setup Complete ==="
Write-Host "Activate the environment:  .\.venv\Scripts\Activate.ps1"
Write-Host "Run tests:                 pytest"
Write-Host "Run electrochem:           python scripts\run_electrochem.py --help"
