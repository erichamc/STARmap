# Container for serving the STARmap pipeline controller app.

FROM tiangolo/uwsgi-nginx-flask:python3.6

LABEL maintainer "Chris Roat <croat@stanford.edu>"

# Tweak nginx configuration.
COPY frontend/conf/buffer-size.conf /etc/nginx/conf.d/

# Needed to set this in order to install packages below.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

# Install needed libraries
RUN apt-get update && apt-get upgrade -y
RUN apt-get install -y \
    graphviz \
    python3-pip

# Setup python environment.
RUN python3.6 -m pip install --upgrade pip pipenv setuptools

# Install python dependencies
COPY frontend/Pipfile frontend/Pipfile.lock /deps/
WORKDIR /deps
RUN pipenv --python 3.6 install --deploy --system

# Install starmap dependency.
COPY starmap /starmap/
RUN pipenv --python 3.6 install --deploy --system --dev

# Put the application code where uwsgi-nginx-flask looks for it.
COPY frontend/frontend /app/
