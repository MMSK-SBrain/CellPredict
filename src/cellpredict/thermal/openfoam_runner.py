"""OpenFOAM thermal case runner with real execution via Docker."""

import shutil
import subprocess
from pathlib import Path

import h5py
import numpy as np

from cellpredict.utils.hdf5_schema import SimulationHDF5
from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()

BLOCKMESH_DICT = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  12
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    format      ascii;
    class       dictionary;
    object      blockMeshDict;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

scale 1;

vertices
(
    (0 0 0)
    ({r_can} 0 0)
    ({r_can} {h} 0)
    (0 {h} 0)
    (0 0 {r_can})
    ({r_can} 0 {r_can})
    ({r_can} {h} {r_can})
    (0 {h} {r_can})
);

blocks
(
    hex (0 1 2 3 4 5 6 7) ({nx} {ny} {nz}) simpleGrading (1 1 1)
);

edges
(
);

boundary
(
    symmetry
    {{
        type symmetry;
        faces
        (
            (0 3 7 4)
        );
    }}
    can
    {{
        type wall;
        faces
        (
            (1 2 6 5)
            (2 3 7 6)
            (0 1 5 4)
        );
    }}
);

// ************************************************************************* //
"""

CONTROL_DICT_LAPLACIAN = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  12
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    format      ascii;
    class       dictionary;
    location    "system";
    object      controlDict;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

application     laplacianFoam;

startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         {end_time};
deltaT          {delta_t};

writeControl    runTime;
writeInterval   {write_interval};

purgeWrite      3;

writeFormat     ascii;
writePrecision  6;

runTimeModifiable true;

functions
{{
    surfaceTemp
    {{
        type            surfaceFieldValue;
        libs            ("libfieldFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   1;
        log             false;
        writeFields     false;
        select          patch;
        name            can;
        operation       areaAverage;
        fields          (T);
    }}
    maxTemp
    {{
        type            volFieldValue;
        libs            ("libfieldFunctionObjects.so");
        writeControl    timeStep;
        writeInterval   1;
        log             false;
        writeFields     false;
        select          all;
        operation       max;
        fields          (T);
    }}
}}

// ************************************************************************* //
"""

FV_SCHEMES = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  12
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      fvSchemes;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

ddtSchemes
{
    default         Euler;
}

gradSchemes
{
    default         Gauss linear;
}

divSchemes
{
    default         none;
}

laplacianSchemes
{
    default         Gauss linear corrected;
}

interpolationSchemes
{
    default         linear;
}

snGradSchemes
{
    default         corrected;
}

// ************************************************************************* //
"""

FV_SOLUTION = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  12
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{
    format      ascii;
    class       dictionary;
    location    "system";
    object      fvSolution;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

solvers
{
    T
    {
        solver          PCG;
        preconditioner  DIC;
        tolerance       1e-06;
        relTol          0;
    }
}

SIMPLE
{
    nNonOrthogonalCorrectors 2;
}

// ************************************************************************* //
"""

PHYSICAL_PROPERTIES = """/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  11
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    format      ascii;
    class       dictionary;
    location    "constant";
    object      physicalProperties;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

DT              DT [0 2 -1 0 0 0 0] {thermal_diffusivity};

// ************************************************************************* //
"""


def _write_field_file(case_dir: Path, name: str, dims: str, internal: str, boundaries: dict) -> None:
    """Write an OpenFOAM field file."""
    content = f"""/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  12
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    format      ascii;
    class       volScalarField;
    location    "0";
    object      {name};
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

dimensions      {dims};

internalField   uniform {internal};

boundaryField
{{
"""
    for patch, bc in boundaries.items():
        content += f"""
    {patch}
    {{
        {bc}
    }}
"""
    content += "}\n\n// ************************************************************************* //\n"
    (case_dir / "0" / name).write_text(content)


def build_laplacian_case(
    case_dir: Path,
    electrochem_h5: Path,
    ambient_temp: float = 298.15,
    end_time: float = 3600.0,
    dt: float = 10.0,
) -> Path:
    """Build a laplacianFoam thermal case with heat source from PyBaMM.

    Uses a simplified cylindrical blockMesh (single region, homogeneous
    jellyroll + can). Heat source is spatially uniform and time-varying
    based on the PyBaMM trajectory.
    """
    case_dir = Path(case_dir)
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True)

    # Load PyBaMM heat generation
    with h5py.File(electrochem_h5, "r") as f:
        time = f["trajectories/time"][()]
        heat_gen = f["trajectories/heat_generation"][()]

    # Average heat generation over the simulation (W/m^3)
    # For the MVP we use a time-averaged uniform source
    avg_heat = float(np.mean(heat_gen))
    if np.isnan(avg_heat) or avg_heat <= 0:
        avg_heat = 1000.0  # fallback

    # Physical dimensions (18650 cell)
    r_can = 9.0e-3  # m
    h = 65.0e-3  # m
    nx, ny, nz = 20, 40, 20

    # Thermal properties for LFP jellyroll
    thermal_diffusivity = 1.0e-6  # m^2/s
    rho = 2000.0  # kg/m^3
    cp = 1000.0  # J/(kg·K)
    rho_cp = rho * cp  # J/(m^3·K)
    # Source term for laplacianFoam: ddt(T) = laplacian(DT, T) + Q/(rho*cp)
    source_term = avg_heat / rho_cp

    # Write blockMeshDict
    (case_dir / "system").mkdir(parents=True)
    (case_dir / "constant").mkdir(parents=True)
    (case_dir / "0").mkdir(parents=True)

    (case_dir / "system" / "blockMeshDict").write_text(
        BLOCKMESH_DICT.format(r_can=r_can, h=h, nx=nx, ny=ny, nz=nz)
    )
    (case_dir / "system" / "controlDict").write_text(
        CONTROL_DICT_LAPLACIAN.format(end_time=end_time, delta_t=dt, write_interval=dt)
    )
    (case_dir / "system" / "fvSchemes").write_text(FV_SCHEMES)
    (case_dir / "system" / "fvSolution").write_text(FV_SOLUTION)
    (case_dir / "constant" / "physicalProperties").write_text(
        PHYSICAL_PROPERTIES.format(thermal_diffusivity=thermal_diffusivity)
    )

    # fvModels: uniform heat source
    fv_models = case_dir / "constant" / "fvModels"
    fv_models.write_text(
        f"""/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  11
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    format      ascii;
    class       dictionary;
    location    "constant";
    object      fvModels;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

heatSource
{{
    type            semiImplicitSource;
    select          all;
    volumeMode      specific;

    sources
    {{
        T
        {{
            explicit    {source_term};
            implicit    0;
        }}
    }}
}}

// ************************************************************************* //
"""
    )

    # Initial temperature field
    _write_field_file(
        case_dir, "T",
        dims="[0 0 0 1 0 0 0]",
        internal=f"{ambient_temp}",
        boundaries={
            "symmetry": "type symmetry;",
            "can": f"type fixedValue; value uniform {ambient_temp};",
        },
    )

    logger.info("Built laplacianFoam case in %s with Q=%.1f W/m^3, source=%.2e K/s", case_dir, avg_heat, source_term)
    return case_dir


def run_openfoam_docker(case_dir: Path) -> None:
    """Run blockMesh + laplacianFoam in the OpenFOAM Docker container."""
    case_dir = case_dir.absolute()
    logger.info("Running OpenFOAM in Docker for %s", case_dir)

    # Run blockMesh
    cmd_bm = [
        "docker", "run", "--rm",
        "--entrypoint", "",
        "-v", f"{case_dir}:/case",
        "-w", "/case",
        "cellpredict-openfoam:latest",
        "bash", "-c", "source /opt/openfoam11/etc/bashrc && blockMesh",
    ]
    logger.info("Running blockMesh...")
    result = subprocess.run(cmd_bm, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error("blockMesh failed: %s", result.stderr)
        raise RuntimeError("blockMesh failed")

    # Run laplacianFoam
    cmd_solve = [
        "docker", "run", "--rm",
        "--entrypoint", "",
        "-v", f"{case_dir}:/case",
        "-w", "/case",
        "cellpredict-openfoam:latest",
        "bash", "-c", "source /opt/openfoam11/etc/bashrc && laplacianFoam",
    ]
    logger.info("Running laplacianFoam...")
    result = subprocess.run(cmd_solve, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error("laplacianFoam failed: %s", result.stderr)
        raise RuntimeError("laplacianFoam failed")

    logger.info("OpenFOAM simulation complete")


def postprocess_openfoam(case_dir: Path) -> dict:
    """Extract surface temperature and max temperature from OpenFOAM outputs.

    Returns dict with time, surface_temp, and max_temp arrays.
    """
    case_dir = Path(case_dir)
    postproc_dir = case_dir / "postProcessing"

    surface_temp_data: list[tuple[float, float]] = []
    max_temp_data: list[tuple[float, float]] = []

    # Read surface patch average
    surface_dir = postproc_dir / "surfaceTemp" / "0"
    if surface_dir.exists():
        for f in sorted(surface_dir.glob("*.dat")):
            with open(f) as fp:
                for line in fp:
                    if line.startswith("#"):
                        continue
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        surface_temp_data.append((float(parts[0]), float(parts[1])))

    # Read volume max
    max_dir = postproc_dir / "maxTemp" / "0"
    if max_dir.exists():
        for f in sorted(max_dir.glob("*.dat")):
            with open(f) as fp:
                for line in fp:
                    if line.startswith("#"):
                        continue
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        max_temp_data.append((float(parts[0]), float(parts[1])))

    if not surface_temp_data:
        logger.warning("No post-processing data found in %s", postproc_dir)
        return {"time": np.array([]), "surface_temp": np.array([]), "max_temp": np.array([])}

    surface_temp_data.sort(key=lambda x: x[0])
    max_temp_data.sort(key=lambda x: x[0])

    return {
        "time": np.array([x[0] for x in surface_temp_data]),
        "surface_temp": np.array([x[1] for x in surface_temp_data]),
        "max_temp": np.array([x[1] for x in max_temp_data]) if max_temp_data else np.array([]),
    }


def run_thermal_simulation(
    case_dir: Path,
    electrochem_h5: Path,
    output_h5: Path,
    ambient_temp: float = 298.15,
    end_time: float = 3600.0,
    dt: float = 10.0,
) -> Path:
    """End-to-end OpenFOAM thermal simulation.

    Builds case, runs blockMesh + laplacianFoam, post-processes, writes HDF5.
    """
    build_laplacian_case(case_dir, electrochem_h5, ambient_temp, end_time, dt)
    run_openfoam_docker(case_dir)
    results = postprocess_openfoam(case_dir)

    h5 = SimulationHDF5(output_h5)
    if len(results["time"]) > 0:
        h5.write_trajectories(
            time=results["time"],
            voltage=np.zeros_like(results["time"]),
            current=np.zeros_like(results["time"]),
            temperature_avg=results["max_temp"] if len(results["max_temp"]) == len(results["time"]) else results["surface_temp"],
            heat_generation=np.zeros_like(results["time"]),
        )
        h5.write_scalars(
            max_temperature=float(results["max_temp"].max()) if len(results["max_temp"]) > 0 else float(results["surface_temp"].max()),
            max_displacement=0.0,
            vent_triggered=False,
        )
    else:
        h5.write_metadata({"status": "postprocessing_failed"})

    logger.info("Thermal HDF5 written to %s", output_h5)
    return output_h5
