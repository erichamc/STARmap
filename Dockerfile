# Image for cluster workers running STARmap pipeline.

# Based on Ubuntu linux distribution.
FROM nvidia/cuda:10.0-cudnn7-runtime-ubuntu18.04

MAINTAINER Chris Roat <croat@stanford.edu>

# Needed so that packages installed in /usr/local are easily available.
ENV PATH /usr/local/bin:$PATH

# Needed to set this in order to install packages below.
# Might be only needed when building on MacOS.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

# Install base environment.
RUN apt-get update
RUN DEBIAN_FRONTEND=noninteractive apt-get install cuda-10-0 -y
RUN apt-get install -y python3-pip

# Setup python environment.
RUN python3.6 -m pip install --upgrade pip pipenv setuptools

# Create a cached docker layer with basic deps installed on full system.
WORKDIR /deps
COPY ./Pipfile ./Pipfile.lock /deps/
RUN pipenv --python 3.6 install --deploy --system

# This should generate a thin docker layer with the up-to-date app code.  It will
# try to add all deps, but most should be already present from the previous layers.
WORKDIR /app
ADD . /app
RUN pipenv --python 3.6 install --deploy --system --dev

CMD ["echo", "Done."]
