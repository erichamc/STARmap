# To get support for GPUs, need to set the COMPOSE_API_VERSION and to install docker-compose via:
# pip install --user git+https://github.com/docker/docker-py.git
# pip install --user git+https://github.com/yoanisgil/compose.git@device-requests

TAG=v0.0.1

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

start: build
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose up -d starmap_notebook starmap_viewer starmap_frontend downsample
	$(info Endpoints)
	$(info notebook: http://127.0.0.1:8888)
	$(info frontend: http://127.0.0.1:8080)
	$(info nglancer: http://127.0.0.1:8181)
	$(info sqsqueue: http://127.0.0.1:9325)
	$(info database: http://127.0.0.1:3307)
	$(info )

init_db:
	@./init_db.sh
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose run starmap_worker python /starmap/starmap/db_create.py

test: export MYSQL_ROOT_PASSWORD=simple
test: export DJ_USER=root
test: export DJ_PASS=simple
test: export JHUB_PASS=test
test: export FRONTEND_SECRET_KEY=test
test: export DATA_DIR=/tmp/testdata
test: export STARMAP_DB_PREFIX=test
test: build_starmap_worker
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose run starmap_worker pytest /starmap -m "not (slow or bigdata)"
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose down --remove-orphans

test: export MYSQL_ROOT_PASSWORD=simple
test: export DJ_USER=root
test: export DJ_PASS=simple
test: export JHUB_PASS=test
test: export FRONTEND_SECRET_KEY=test
test: export DATA_DIR=/tmp/testdata
test: export STARMAP_DB_PREFIX=test
test_slow: build_starmap_worker
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose run starmap_worker pytest /starmap -m "slow and not bigdata"
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose down --remove-orphans

stop:
	@TAG=$(TAG) docker-compose stop

restart:
	@make -s stop
	@make -s start

push: build
	@TAG=$(TAG) docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_viewer

clean:
	@docker system prune --volumes --force
