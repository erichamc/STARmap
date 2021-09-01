# Helpful targets for common chores.

# Use docker-compose 1.28.0:
# sudo curl -L "https://github.com/docker/compose/releases/download/1.28.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose

# All subdirectories should have same version -- use the starmap version.
# Tags cannot contain plus sign:
# https://docs.docker.com/engine/reference/commandline/tag/
.EXPORT_ALL_VARIABLES:
TAG = $(shell python3 starmap/setup.py --version version | tr + -)
COMPOSE_DOCKER_CLI_BUILD = 0

build_base:
	docker-compose build --quiet --parallel miniforge3 base_notebook
	docker-compose build --quiet --parallel dask_worker dask_notebook

build: build_base
	docker-compose build --quiet --parallel starmap_worker starmap_notebook starmap_viewer starmap_frontend

push: build
	docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_frontend

build_worker:
	docker-compose build miniforge3 dask_worker starmap_worker

smoke_test:
	docker-compose run --remove-orphans test pytest -m smoke /starmap

pipeline_test:
	docker-compose run --remove-orphans test pytest /starmap/starmap/pipeline/tests/test_pipeline.py

segmentation_test:
	docker-compose run --remove-orphans test pytest /starmap/starmap/segmentation
