ARG BASE_CONTAINER
FROM ${BASE_CONTAINER} AS base

LABEL maintainer="Chris Roat <croat@stanford.edu>"

USER root
# If building a notebook, install as $NB_USER in $HOME, else install as root in /root.
ENV USER_INSTALL=${NB_USER:-root}
ENV HOMEDIR=${HOME:-/root}

RUN apt-get update \
    && apt-get install -yq --no-install-recommends \
    curl \
    openmpi-bin \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Google Cloud SDK
WORKDIR /google_cloud_sdk
RUN echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
RUN curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | apt-key --keyring /usr/share/keyrings/cloud.google.gpg add -
RUN apt-get update && apt-get install -y google-cloud-sdk && apt-get clean

# Install terastitcher
WORKDIR /terastitcher
RUN gsutil cp gs://starmap-prod/source_code/TeraStitcher-portable-1.11.11-szbuf-1-Linux.tar.gz ./tstitcher.tgz \
    && tar -zxvf ./tstitcher.tgz \
    && mv bin/terastitcher bin/teraconverter bin/mergedisplacements pyscripts/parastitcher.py pyscripts/paraconverter.py /usr/local/bin

ENV PATH /usr/local/bin:$PATH

WORKDIR ${HOMEDIR}

# Installing starmap dependencies can be automatically done below as part of "pip install /starmap".
# However, that means every time the starmap code changes, these dependencies will be re-computed,
# re-downloaded, and re-installed.  Since the dependencies change less often than the source code,
# we take advantage of docker's caching of build steps, and install the dependencies early.

######################################################################################
# Using multi-stage build for python wheels that needs 2 gigabytes of deps to build. #
######################################################################################

FROM base AS wheel_builder

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    g++ \
    libopenmpi-dev \
    gcc python3-dev python3-setuptools \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
ENV LIBRARY_PATH /usr/local/cuda/lib64/stubs

USER $USER_INSTALL
RUN mkdir ${HOMEDIR}/wheels
WORKDIR ${HOMEDIR}/wheels

# crcmod needs to be compiled for gsutil chunked upload/download.
# kimimaro needed by igneous
# mpi4py needed to run terastitcher in parallel mode
# neuroglancer is direct dependency without wheels
# psutil pinned by cloud-volume
RUN pip wheel \
    crcmod==1.7 \
    kimimaro==2.0.0 \
    mpi4py==3.0.3 \
    neuroglancer==2.15 \
    psutil==5.4.3

###############################################################
# Install final deps using wheels out of wheel_builder stage  #
###############################################################

FROM base AS starmap

ENV GROUP_INSTALL=${NB_GID:-root}
COPY --chown=${USER_INSTALL}:${GROUP_INSTALL} --from=wheel_builder ${HOMEDIR}/wheels ${HOMEDIR}/wheels

USER $USER_INSTALL
COPY requirements.txt /starmap/requirements.txt
ENV PIP_NO_CACHE_DIR=1
# Uninstalls original fsspec so the github tagged version in requirements.txt will get used.
# The github tagged version is needed for bugfixes around large xfers on GCS and a pickling problem.
# It is unclear why requirements.txt does not install.
RUN pip uninstall -y fsspec
RUN pip install --find-links ${HOMEDIR}/wheels \
    crcmod==1.7 \
    kimimaro==2.0.0 \
    mpi4py==3.0.3 \
    neuroglancer==2.15 \
    psutil==5.4.3 \
    && pip install --find-links ${HOMEDIR}/wheels --requirement /starmap/requirements.txt \
    && rm -rf ${HOMEDIR}/wheels

# Pick up fix for dask bug that causes duplicate featurization computations.
# https://github.com/dask/dask/pull/6801
# TODO: Remove once dask > 2.30.0 released
RUN pip install git+https://github.com/dask/dask.git@3c64a88034beb9b940102bd5d01414c10e15f032

COPY . /starmap/
RUN pip install --no-deps /starmap
