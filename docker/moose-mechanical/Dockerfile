# MOOSE Framework for thermo-mechanical simulations
# Uses the official Idaho National Lab image.
# NOTE: This image is typically x86_64. On Apple Silicon, use Docker Rosetta 2.

FROM idaholab/moose:latest

USER root

# Install additional utilities
RUN apt-get update && apt-get install -y \
    vim \
    git \
    hdf5-tools \
    && rm -rf /var/lib/apt/lists/*

# MOOSE environment is already configured in the base image
WORKDIR /case

ENTRYPOINT ["/bin/bash", "-lc"]
CMD ["moose --version"]
