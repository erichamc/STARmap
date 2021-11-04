ARG BASE_CONTAINER
ARG DEVEL_CONTAINER

##############################################
# Build terastitcher on seperate devel image #
##############################################
FROM ${DEVEL_CONTAINER} AS terastitcher_builder

# Need commit that patches a memory allocation error.
# While volumeconverter is not directly needed, the build
# will not work without specifying it.
# Only supports through gcc 8.  Extra cmake args to use when building on
# newer systems with later versions of gcc:
#   -DCMAKE_C_COMPILER=/usr/bin/gcc-8
#   -DCMAKE_CXX_COMPILER=/usr/bin/g++-8
ENV DEBIAN_FRONTEND noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends git cmake \
    && git clone https://github.com/deisseroth-lab/TeraStitcher.git \
    && cd TeraStitcher \
    && git checkout 2afbd77a7a194331ad198003237af4bd61502fd6 \
    && cmake \
    -DWITH_CUDA=1 \
    -DWITH_UTILITY_MODULE_teraconverter:BOOL=1 \
    -DWITH_UTILITY_MODULE_volumeconverter:BOOL=1 \
    -DWITH_UTILITY_MODULE_mergedisplacements:BOOL=1 \
    -S src/ \
    && make

FROM ${BASE_CONTAINER} AS base

LABEL maintainer="Chris Roat <croat@stanford.edu>"

COPY --from=terastitcher_builder \
    TeraStitcher/bin/terastitcher \
    TeraStitcher/bin/teraconverter \
    TeraStitcher/bin/mergedisplacements \
    TeraStitcher/src/utils/pyscripts/paraconverter.py \
    TeraStitcher/src/utils/pyscripts/Parastitcher.py \
    /usr/local/bin/

USER root
# If building a notebook, install as $NB_USER in $HOME, else install as root in /root.
ENV USER_INSTALL=${NB_USER:-root}
ENV HOMEDIR=${HOME:-/root}
ENV PATH /usr/local/bin:$PATH

# Install openmpi, Google Cloud SDK, and Fiji.  Fiji includes the "Diffraction PSF 3D"
# plugin. Fiji is limited to version 1.51 because later version no longer run the plugin.
# openssh-client is needed because openmpi checks for the existance of ssh.
ENV DEBIAN_FRONTEND noninteractive
RUN apt-get update \
    && apt-get install -yq --no-install-recommends \
    curl \
    openmpi-bin \
    openssh-client \
    && echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
    | tee -a /etc/apt/sources.list.d/google-cloud-sdk.list \
    && curl https://packages.cloud.google.com/apt/doc/apt-key.gpg \
    | apt-key --keyring /usr/share/keyrings/cloud.google.gpg add - \
    && apt-get update \
    && apt-get install -y google-cloud-sdk \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && gsutil cp gs://starmap-prod/source_code/fiji-linux64-1.51w.tgz /tmp \
    && mkdir /opt/fiji \
    && tar -xzf /tmp/fiji-linux64-1.51w.tgz -C /opt/fiji \
    && ln -s /opt/fiji/Fiji.app/ImageJ-linux64 /usr/local/bin/fiji \
    && rm -rf /tmp/fiji-linux64-1.51w.tgz

WORKDIR ${HOMEDIR}

###############################################################################
# Using multi-stage build for python wheels needs gigabytes of deps to build. #
###############################################################################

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
# mpi4py needed to run terastitcher in parallel mode
# posix-ipc needed for igneous-pipeline
RUN pip wheel \
    crcmod==1.7 \
    mpi4py==3.0.3 \
    posix-ipc==1.0.5

###############################################################
# Install final deps using wheels out of wheel_builder stage  #
###############################################################

FROM base AS starmap_base

ENV GROUP_INSTALL=${NB_GID:-root}
COPY --chown=${USER_INSTALL}:${GROUP_INSTALL} --from=wheel_builder ${HOMEDIR}/wheels ${HOMEDIR}/wheels

USER $USER_INSTALL
ENV PIP_NO_CACHE_DIR=1

# Install:
# - custom-built wheels
# - jupyter-server-proxy for notebook
# - igneous in order to use its command-line interface
RUN pip install --find-links ${HOMEDIR}/wheels \
    crcmod==1.7 \
    mpi4py==3.0.3 \
    posix-ipc==1.0.5 \
    jupyter-server-proxy \
    igneous-pipeline \
    && rm -rf ${HOMEDIR}/wheels

# Installing starmap dependencies can be automatically done below as part of "pip install /starmap".
# However, that means every time the starmap code changes, these dependencies will be re-computed,
# re-downloaded, and re-installed.  Since the dependencies change less often than the source code,
# we take advantage of docker's caching of build steps, and install the dependencies early.
COPY requirements.txt requirements_dev.txt /starmap/
RUN pip install --requirement /starmap/requirements.txt \
    && pip install --requirement /starmap/requirements_dev.txt

COPY . /starmap/
RUN pip install --no-deps /starmap

RUN pip install git+https://github.com/dask/dask.git@e488fbd413bbc52707012158624513ed8d95dd4a \
    git+https://github.com/fjetter/distributed.git@5795c5bb8b2a9b162cbc575ac04037510c22fb33
