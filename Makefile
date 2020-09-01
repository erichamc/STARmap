# To get support for GPUs, need to set the COMPOSE_API_VERSION and to install docker-compose via:
# pip install --user git+https://github.com/docker/docker-py.git
# pip install --user git+https://github.com/yoanisgil/compose.git@device-requests

TAG=v0.0.1

build:
	@make -s build_base
	@make -s build_starmap

build_base:
	@TAG=$(TAG) docker-compose build --parallel dask_gpu_worker dask_gpu_notebook

build_starmap:
	@TAG=$(TAG) docker-compose build --parallel starmap_worker starmap_notebook starmap_viewer starmap_frontend

start:
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose up -d datajoint_db amazon_sqs downsample starmap_notebook starmap_viewer starmap_frontend

init_db:
	@./init_db.sh
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose run starmap_worker python /starmap/starmap/db_create.py

test: build_base build_starmap
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose run starmap_worker pytest /starmap/starmap -m "not (db or slow or bigdata)"

test_slow: build_base build_starmap
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose run starmap_worker pytest /starmap/starmap -m "slow"

stop:
	@TAG=$(TAG) docker-compose stop

restart:
	@make -s stop
	@make -s start

push: build_base build_starmap
	@TAG=$(TAG) docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_viewer

clean:
	@docker system prune --volumes --force
