"""OpenFOAM thermal case template generator and runner."""

import shutil
import subprocess
from pathlib import Path

import numpy as np

from cellpredict.utils.logging_utils import setup_logging

logger = setup_logging()

# Default OpenFOAM case structure for buoyantBoussinesqPimpleFoam
CASE_FILES = {
    "system/controlDict": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    object      controlDict;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

application     buoyantBoussinesqPimpleFoam;

startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         {end_time};
deltaT          {delta_t};

writeControl    runTime;
writeInterval   {write_interval};

purgeWrite      0;

writeFormat     ascii;
writePrecision  6;
writeCompression off;

timeFormat      general;
timePrecision   6;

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
        regionType      patch;
        name            can;
        operation       areaAverage;
        fields          (T);
    }}
}}
// ************************************************************************* //
""",
    "system/fvSchemes": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    div(phi,U)      Gauss linearUpwind grad(U);
    div(phi,T)      Gauss linearUpwind grad(T);
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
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
""",
    "system/fvSolution": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    p_rgh
    {
        solver          GAMG;
        tolerance       1e-6;
        relTol          0.1;
        smoother        GaussSeidel;
    }

    U
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        tolerance       1e-6;
        relTol          0.1;
        nSweeps         1;
    }

    T
    {
        solver          smoothSolver;
        smoother        GaussSeidel;
        tolerance       1e-6;
        relTol          0.1;
        nSweeps         1;
    }
}

PIMPLE
{
    momentumPredictor yes;
    nCorrectors     2;
    nNonOrthogonalCorrectors 0;
    pRefCell        0;
    pRefValue       0;
}

relaxationFactors
{
    fields
    {
        p_rgh           0.7;
    }
    equations
    {
        U               0.3;
        T               0.5;
    }
}

// ************************************************************************* //
""",
    "constant/thermophysicalProperties": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    location    "constant";
    object      thermophysicalProperties;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

dictionary
{
    thermoType
    {
        type            heRhoThermo;
        mixture         pureMixture;
        transport       const;
        thermo          hConst;
        equationOfState rhoConst;
        specie          specie;
        energy          sensibleEnthalpy;
    }

    mixture
    {
        specie
        {
            nMoles      1;
            molWeight   28.9;
        }
        thermodynamics
        {
            Cp          1005;
            Hf          0;
        }
        transport
        {
            mu          1.8e-5;
            Pr          0.7;
        }
        equationOfState
        {
            rho         1.2;
        }
    }
}

// ************************************************************************* //
""",
    "constant/g": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    location    "constant";
    object      g;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

dimensions      [0 1 -2 0 0 0 0];
value           (0 -9.81 0);

// ************************************************************************* //
""",
    "constant/momentumTransport": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    location    "constant";
    object      momentumTransport;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

simulationType  laminar;

// ************************************************************************* //
""",
    "constant/transportProperties": """/*--------------------------------*- C++ -*----------------------------------*\\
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
    location    "constant";
    object      transportProperties;
}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

dimensions      [0 2 -1 0 0 0 0];

nu              1.5e-05;

beta            3.3e-03;

TRef            300;

Pr              0.7;

Prt             0.85;

// ************************************************************************* //
""",
}

BOUNDARY_CONFIG = {
    "top": {
        "type": "patch",
        "U": "type slip;",
        "T": "type fixedValue; value uniform {ambient_temp};",
        "p_rgh": "type fixedFluxPressure;",
    },
    "bottom": {
        "type": "patch",
        "U": "type slip;",
        "T": "type fixedValue; value uniform {ambient_temp};",
        "p_rgh": "type fixedFluxPressure;",
    },
    "sides": {
        "type": "patch",
        "U": "type slip;",
        "T": "type fixedValue; value uniform {ambient_temp};",
        "p_rgh": "type fixedFluxPressure;",
    },
    "can": {
        "type": "wall",
        "U": "type noSlip;",
        "T": "type externalWallHeatFluxTemperature; kappa solidThermo; Ta uniform {ambient_temp}; h uniform {h_conv}; emissivity {emissivity}; value uniform {ambient_temp};",
        "p_rgh": "type fixedFluxPressure;",
    },
}


def _write_field(case_dir: Path, name: str, dims: list[int], internal: float, boundaries: dict[str, str]) -> None:
    """Write an OpenFOAM field file (0/U, 0/T, etc.)."""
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

dimensions      [{dims[0]} {dims[1]} {dims[2]} {dims[3]} {dims[4]} {dims[5]} {dims[6]}];

internalField   uniform {internal};

boundaryField
{{
"""
    for patch_name, bc in boundaries.items():
        content += f"""
    {patch_name}
    {{
        {bc}
    }}
"""
    content += "}\n\n// ************************************************************************* //\n"
    (case_dir / "0" / name).write_text(content)


def generate_thermal_case(
    case_dir: Path,
    ambient_temp: float = 298.15,
    end_time: float = 3600.0,
    delta_t: float = 1.0,
    h_conv: float = 5.0,
    emissivity: float = 0.8,
    heat_source_w_per_m3: float | None = None,
) -> Path:
    """Generate a minimal buoyantBoussinesqPimpleFoam case for cell thermal simulation.

    Args:
        case_dir: Directory to create the case in.
        ambient_temp: Ambient temperature (K).
        end_time: Simulation end time (s).
        delta_t: Time step (s).
        h_conv: Heat transfer coefficient (W/m^2/K).
        emissivity: Surface emissivity.
        heat_source_w_per_m3: Uniform volumetric heat source in the cell region (W/m^3).
            If None, no heat source is added.

    Returns:
        Path to the case directory.
    """
    case_dir = Path(case_dir)
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)

    # Write standard files
    for rel_path, template in CASE_FILES.items():
        file_path = case_dir / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(
            template.format(
                end_time=end_time,
                delta_t=delta_t,
                write_interval=min(60.0, end_time / 10),
            )
        )

    # Write fvOptions for heat source
    if heat_source_w_per_m3 is not None:
        fv_options = case_dir / "constant" / "fvOptions"
        fv_options.write_text(
            f"""/*--------------------------------*- C++ -*----------------------------------*\\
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
    location    "constant";
    object      fvOptions;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

heatSource
{{
    type            scalarSemiImplicitSource;
    active          true;
    selectionMode   cellZone;
    cellZone        cell;

    scalarSemiImplicitSourceCoeffs
    {{
        volumeMode      absolute;
        injectionRateSuSp
        {{
            T           ({heat_source_w_per_m3} 0);
        }}
    }}
}}

// ************************************************************************* //
"""
        )

    # Write initial fields
    (case_dir / "0").mkdir(exist_ok=True)

    # Temperature
    _write_field(
        case_dir, "T",
        dims=[0, 0, 0, 1, 0, 0, 0],
        internal=ambient_temp,
        boundaries={
            "top": f"type fixedValue; value uniform {ambient_temp};",
            "bottom": f"type fixedValue; value uniform {ambient_temp};",
            "sides": f"type fixedValue; value uniform {ambient_temp};",
            "can": f"type externalWallHeatFluxTemperature; kappa solidThermo; Ta uniform {ambient_temp}; h uniform {h_conv}; emissivity {emissivity}; value uniform {ambient_temp};",
        },
    )

    # Pressure
    _write_field(
        case_dir, "p_rgh",
        dims=[0, 2, -2, 0, 0, 0, 0],
        internal=0,
        boundaries={
            "top": "type fixedFluxPressure;",
            "bottom": "type fixedFluxPressure;",
            "sides": "type fixedFluxPressure;",
            "can": "type fixedFluxPressure;",
        },
    )

    # Velocity
    (case_dir / "0" / "U").write_text(
        f"""/*--------------------------------*- C++ -*----------------------------------*\\
  =========                 |
  \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox
   \\    /   O peration     | Website:  https://openfoam.org
    \\  /    A nd           | Version:  12
     \\/     M anipulation  |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    format      ascii;
    class       volVectorField;
    location    "0";
    object      U;
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

dimensions      [0 1 -1 0 0 0 0];

internalField   uniform (0 0 0);

boundaryField
{{
    top
    {{
        type slip;
    }}
    bottom
    {{
        type slip;
    }}
    sides
    {{
        type slip;
    }}
    can
    {{
        type noSlip;
    }}
}}

// ************************************************************************* //
"""
    )

    logger.info("Generated OpenFOAM thermal case in %s", case_dir)
    return case_dir


def run_openfoam_case(case_dir: Path) -> None:
    """Run an OpenFOAM case in the Docker container."""
    case_dir = case_dir.absolute()
    logger.info("Running OpenFOAM case: %s", case_dir)

    # Check if blockMesh has been run (polyMesh exists)
    if not (case_dir / "constant" / "polyMesh" / "faces").exists():
        logger.warning("No mesh found in %s. Run blockMesh first.", case_dir)
        raise RuntimeError("Mesh not generated. Run blockMesh before solving.")

    cmd = [
        "docker", "run", "--rm",
        "-v", f"{case_dir}:/case",
        "-w", "/case",
        "cellpredict-openfoam:latest",
        "-c", "buoyantBoussinesqPimpleFoam",
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    logger.info("OpenFOAM simulation complete")
