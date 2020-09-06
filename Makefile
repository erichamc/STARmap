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

test_db:
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose -f docker-compose.test.yml up --abort-on-container-exit datajoint_db starmap_worker
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose -f docker-compose.test.yml down --volumes

test_smoke:
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose -f docker-compose.test.yml run starmap_worker pytest /starmap/starmap -m "not (db or bigdata or slow)"

test_slow:
	@COMPOSE_API_VERSION=auto TAG=$(TAG) docker-compose -f docker-compose.test.yml run starmap_worker pytest /starmap/starmap -m "slow and not bigdata"

test: test_smoke test_slow test_db

stop:
	@TAG=$(TAG) docker-compose stop

restart:
	@make -s stop
	@make -s start

push: build
	@TAG=$(TAG) docker-compose push starmap_worker starmap_notebook starmap_viewer starmap_viewer

clean:
	@docker system prune --volumes --force
