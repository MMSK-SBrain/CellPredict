# OpenFOAM v11 (Foundation) for thermal simulations
# Uses the official Foundation image. On Apple Silicon, runs via Rosetta 2.

FROM openfoam/openfoam11-paraview510:latest

USER root

# Install additional utilities
RUN apt-get update && apt-get install -y \
    vim \
    git \
    hdf5-tools \
    && rm -rf /var/lib/apt/lists/*

# OpenFOAM environment is already configured in the base image
WORKDIR /case

ENTRYPOINT ["/bin/bash", "-lc"]
CMD ["foamVersion"]
