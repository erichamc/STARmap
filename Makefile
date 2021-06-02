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


# TODO: Everything below is not working at the moment.

# Env vars needed:
#  MYSQL_ROOT_PASSWORD
#  DJ_USER
#  DJ_PASS
#  SECRET_KEY
#  TMPDIR
#  STARMAP_DB_PREFIX
#  FRONTEND_CLIENT_ID (optional)
#  FRONTEND_CLIENT_SECRET (only needed if FRONTEND_CLIENT_ID specified)
start: build
	@TAG=$(TAG) docker-compose up -d starmap_notebook starmap_viewer starmap_frontend downsample
	$(info )
	$(info -- Endpoints --)
	$(info frontend: http://127.0.0.1:8080)
	$(info nglancer: http://127.0.0.1:8181)
	$(info notebook: http://127.0.0.1:8282)
	$(info sqsqueue: http://127.0.0.1:9325)
	$(info database: http://127.0.0.1:3307)
	$(info )

test_be: build_worker
	$(eval TMPDIR := $(shell mktemp -d))
	@TAG=$(TAG) TMPDIR=$(TMPDIR) MYSQL_ROOT_PASSWORD=FOO DJ_USER=root DJ_PASS=FOO docker-compose run starmap_worker pytest "not bigdata and not db"
	@TAG=$(TAG) docker-compose down --remove-orphans

test_be_pipeline: build_worker
	$(eval TMPDIR := $(shell mktemp -d))
	@TAG=$(TAG) TMPDIR=$(TMPDIR) MYSQL_ROOT_PASSWORD=FOO DJ_USER=root DJ_PASS=FOO docker-compose run starmap_worker pytest /starmap/starmap/pipeline_test.py::test_full_after_stack
	@TAG=$(TAG) docker-compose down --remove-orphans

test_be_smoke: build_worker
	$(eval TMPDIR := $(shell mktemp -d))
	@TAG=$(TAG) TMPDIR=$(TMPDIR) docker-compose run starmap_worker pytest /starmap -m smoke
	@TAG=$(TAG) docker-compose down --remove-orphans

stop:
	@TAG=$(TAG) docker-compose stop

down:
	@TAG=$(TAG) docker-compose down

restart:
	@make -s stop
	@make -s start

clean:
	@docker system prune --volumes --force
