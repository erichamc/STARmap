# Image for cluster workers running STARmap pipeline.
# NOTE: Python2 is needed for Terastitching in parallel

# Based on Ubuntu linux distribution, but with nvidia and cuda libraries setup.
FROM nvidia/cuda:10.0-cudnn7-runtime-ubuntu18.04

LABEL maintainer "Chris Roat <croat@stanford.edu>"

# Needed so that packages installed in /usr/local are easily available.
ENV PATH /usr/local/bin:$PATH

# Needed to set this in order to install packages below.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

# Install Ubuntu packages.
RUN apt-get update && apt-get upgrade -y
RUN DEBIAN_FRONTEND=noninteractive apt-get install -y \
    apt-transport-https \
    ca-certificates \
    curl \
    cuda-10-0 \
    libopenmpi-dev \
    openmpi-bin \
    python-pip \
    python3-pip \
    ssh \
    unzip

# Install Google Cloud SDK
WORKDIR /google_cloud_sdk
RUN echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
RUN curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo apt-key --keyring /usr/share/keyrings/cloud.google.gpg add -
RUN apt-get update && apt-get install -y google-cloud-sdk

# Install terastitcher
WORKDIR /terastitcher
RUN gsutil cp gs://starmap-prod/source_code/TeraStitcher-portable-1.11.6-Linux.zip .
RUN unzip TeraStitcher-portable-1.11.6-Linux.zip
RUN mv TeraStitcher-portable-1.11.6-Linux/terastitcher TeraStitcher-portable-1.11.6-Linux/teraconverter /usr/local/bin
RUN gsutil cp \
    gs://starmap-prod/source_code/paraconverter2.2.2.py \
    gs://starmap-prod/source_code/parastitcher2.0.1.py \
    /usr/local/bin

# Setup python environment.
RUN pip2 install --upgrade pip mpi4py
RUN pip3 install --upgrade pip pipenv setuptools

# Create a cached docker layer with basic deps installed on full system.
WORKDIR /deps
COPY ./Pipfile ./Pipfile.lock /deps/
RUN pipenv --three install --deploy --system

# This should generate a thin docker layer with the up-to-date app code.  It will
# try to add all deps, but most should be already present from the previous layer.
WORKDIR /app
COPY . /app/
RUN pipenv --three install --deploy --system --dev

RUN mkdir /work
# Do not run CMD as and execution list (CMD ["...", "..."]) because that is not run via shell
# and will not pick up environmental variables properly.
CMD python3 starmap/datajoint/pipeline_run.py --pipeline=thick --loop
