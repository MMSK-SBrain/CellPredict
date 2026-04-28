# preCICE coupling middleware (Phase 1B)
# Placeholder image built alongside others; not used in MVP.

FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    software-properties-common \
    wget \
    git \
    cmake \
    build-essential \
    libeigen3-dev \
    libxml2-dev \
    libboost-all-dev \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Install preCICE from PPA
RUN add-apt-repository ppa:precice/stable \
    && apt-get update \
    && apt-get install -y libprecice2-dev precice-tools \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /case

ENTRYPOINT ["/bin/bash", "-lc"]
CMD ["precice-tools version"]
