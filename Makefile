# Helpful targets for common chores.

.EXPORT_ALL_VARIABLES:

# All subdirectories should have same version -- use the starmap version.
# Tags cannot contain plus sign:
# https://docs.docker.com/engine/reference/commandline/tag/
TAG = $(shell python3 starmap/setup.py --version version | tr + -)

# Turn off native builds, which are having SSL mismatch issues
COMPOSE_DOCKER_CLI_BUILD = 0

docs:
	$(MAKE) -C docs html

build_base:
	docker-compose build --quiet --parallel miniforge3 base_notebook
	docker-compose build --progress=plain --parallel dask_worker dask_notebook

build: build_base
	docker-compose build --progress=plain --parallel starmap_worker starmap_notebook starmap_viewer starmap_frontend

push: build
	docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_frontend

# Testing

build_worker:
	docker-compose build miniforge3 dask_worker starmap_worker

smoke_test:
	docker-compose -f docker-compose.test.yml run test pytest -m smoke /starmap

pipeline_test:
	docker-compose -f docker-compose.test.yml run test pytest /starmap/starmap/pipeline/tests/test_pipeline.py

pipeline_preprocess_test:
	docker-compose -f docker-compose.test.yml run test pytest /starmap/starmap/pipeline/tests/test_pipeline_preprocess.py

segmentation_test:
	docker-compose -f docker-compose.test.yml run test pytest /starmap/starmap/segmentation

terastitcher_test:
	docker-compose -f docker-compose.test.yml run test pytest /starmap/starmap/stitch/tests/test_stitch.py::test_terastitch[True]

.PHONY: docs
