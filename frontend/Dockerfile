# Container for serving the STARmap pipeline controller app.

FROM tiangolo/uwsgi-nginx-flask:python3.8-2021-10-26

LABEL maintainer "Chris Roat <croat@stanford.edu>"

# Needed to set this in order to install packages below.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

# Install needed libraries
RUN apt-get update && apt-get install -y \
    graphviz \
    python3-pip \
    libgraphviz-dev

# Only allow 1 uswgi processes.  Otherwise, database connections may get stale and
# provide different views of the database.
# UWSGI_CHEAPER is the starting number of processes (default 2)
# UWSGI_PROCESSES is the maximum number of processes (default 16)
ENV UWSGI_CHEAPER 0
ENV UWSGI_PROCESSES 1
ENV STATIC_PATH /app/app/static
ENV UWSGI_BUFFER_SIZE 32768

# Setup python environment.
RUN python3.8 -m pip install --upgrade pip pipenv setuptools

# Install python dependencies
COPY requirements.txt /frontend/requirements.txt
ENV PIP_NO_CACHE_DIR=1
RUN pip install --requirement /frontend/requirements.txt

# Tweaks we need in the nginx configuration.
COPY conf/buffer-size.conf /etc/nginx/conf.d/

# Put the application code where uwsgi-nginx-flask looks for it.
COPY app /app/
