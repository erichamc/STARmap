# Helpful targets for common chores.

# All subdirectories should have same version -- use the starmap version.
# Tags cannot contain plus sign:
# https://docs.docker.com/engine/reference/commandline/tag/
TAG := $(shell python3 starmap/setup.py --version version | tr + -)

build: build_starmap

build_base:
	@TAG=$(TAG) docker-compose build --quiet --parallel dask_gpu_worker dask_gpu_notebook

build_starmap: build_base
	@TAG=$(TAG) docker-compose build --quiet --parallel starmap_worker starmap_notebook starmap_viewer starmap_frontend

build_starmap_worker: build_base
	@TAG=$(TAG) docker-compose build starmap_worker

build_viewer:
	@TAG=$(TAG) docker-compose build starmap_viewer

push_viewer: build_viewer
	@TAG=$(TAG) docker-compose push starmap_viewer

build_frontend:
	@TAG=$(TAG) docker-compose build starmap_frontend

push_frontend: build_frontend
	@TAG=$(TAG) docker-compose push starmap_frontend
	kubectl rollout restart deployment starchart-frontend -n starmap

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

test_be: build_starmap_worker
	$(eval TMPDIR := $(shell mktemp -d))
	@TAG=$(TAG) TMPDIR=$(TMPDIR) MYSQL_ROOT_PASSWORD=FOO DJ_USER=root DJ_PASS=FOO docker-compose run starmap_worker pytest "not bigdata and not db"
	@TAG=$(TAG) docker-compose down --remove-orphans

test_be_pipeline: build_starmap_worker
	$(eval TMPDIR := $(shell mktemp -d))
	@TAG=$(TAG) TMPDIR=$(TMPDIR) MYSQL_ROOT_PASSWORD=FOO DJ_USER=root DJ_PASS=FOO docker-compose run starmap_worker pytest /starmap/starmap/pipeline_test.py::test_full_after_stack
	@TAG=$(TAG) docker-compose down --remove-orphans

test_be_smoke: build_starmap_worker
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

push: build
	@TAG=$(TAG) docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_viewer starmap_frontend dask_gpu_worker dask_gpu_notebook

clean:
	@docker system prune --volumes --force
