# Helpful targets for common chores.

# All subdirectories should have same version -- use the starmap version.
# Tags cannot contain plus sign:
# https://docs.docker.com/engine/reference/commandline/tag/
TAG := $(shell python3 starmap/setup.py --version version | tr + -)

push: build
	@TAG=$(TAG) docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_viewer starmap_frontend dask_gpu_worker dask_gpu_notebook

build: build_base
	@TAG=$(TAG) docker-compose build --quiet --parallel starmap_worker starmap_notebook starmap_viewer starmap_frontend

build_base:
	@TAG=$(TAG) docker-compose build --quiet --parallel dask_gpu_worker dask_gpu_notebook

build_worker: build_base
	@TAG=$(TAG) docker-compose build starmap_worker
