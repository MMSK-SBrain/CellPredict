# Gmsh meshing environment with Python API
# Gmsh Python wheels include the binary, so any Python image works.

FROM python:3.12-slim

WORKDIR /work

# Install gmsh and meshio for format conversion
RUN pip install --no-cache-dir gmsh meshio h5py numpy

# Default: run python scripts
ENTRYPOINT ["python"]
CMD ["--version"]
