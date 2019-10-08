# Image for cluster workers running datajoint pipeline for STARmap.

# Based on Ubuntu linux distribution.
FROM ubuntu:18.04
MAINTAINER Chris Roat <croat@stanford.edu>

# Needed so that packages installed in /usr/local are easily available.
ENV PATH /usr/local/bin:$PATH

# Needed to set this in order to install packages below.
# Might be only needed when building on MacOS.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

# Install base environment.
RUN apt-get update
RUN apt-get -y dist-upgrade
RUN apt-get install -y python3-pip python3.7 lsb-release curl

# Install gcsfuse
RUN echo "deb http://packages.cloud.google.com/apt gcsfuse-$(lsb_release -c -s) main" | tee /etc/apt/sources.list.d/gcsfuse.list; \
    curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | apt-key add - && \
    apt-get update && apt-get install -y gcsfuse

# Setup python environment.
RUN python3.7 -m pip install --upgrade pip pipenv setuptools

# Create a cached docker layer with basic deps installed on full system.
WORKDIR /deps
COPY ./Pipfile ./Pipfile.lock /deps/
RUN pipenv --python 3.7 install --deploy --system

# This should generate a thin docker layer with the up-to-date app code.  It will
# try to add all deps, but most should be cached in the previous layers.
WORKDIR /app
ADD . /app
RUN pipenv --python 3.7 install --deploy --system --dev

# Mount the cloud bucket.
RUN mkdir /starmap-dev
CMD ["gcsfuse", "--implicit-dirs", "starmap-dev", "/starmap-dev"]
