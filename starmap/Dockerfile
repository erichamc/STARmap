ARG BASE_CONTAINER
FROM ${BASE_CONTAINER} AS base

LABEL maintainer="Chris Roat <croat@stanford.edu>"

USER root
# If building a notebook, install as $NB_USER in $HOME, else install as root in /root.
ENV USER_INSTALL=${NB_USER:-root}
ENV HOMEDIR=${HOME:-/root}

RUN apt-get update \
    && apt-get install -yq --no-install-recommends \
    cmake \
    curl \
    openmpi-bin \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Google Cloud SDK
WORKDIR /google_cloud_sdk
RUN echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
RUN curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | apt-key --keyring /usr/share/keyrings/cloud.google.gpg add -
RUN apt-get update && apt-get install -y google-cloud-sdk && apt-get clean

ENV PATH /usr/local/bin:$PATH

# Install terastitcher
# Checkout commit that patches a memory allocation error.
# While volumeconverter is not directly needed, the build
# will not work without specifying it.
WORKDIR /terastitcher
# Only supports through gcc 8.  Extra cmake args to use when building on
# newer systems with later versions of gcc:
#   -DCMAKE_C_COMPILER=/usr/bin/gcc-8
#   -DCMAKE_CXX_COMPILER=/usr/bin/g++-8
RUN git clone https://github.com/deisseroth-lab/TeraStitcher.git \
    && cd TeraStitcher \
    && git checkout 2afbd77a7a194331ad198003237af4bd61502fd6 \
    && cmake \
    -DWITH_CUDA=1 \
    -DWITH_UTILITY_MODULE_teraconverter:BOOL=1 \
    -DWITH_UTILITY_MODULE_volumeconverter:BOOL=1 \
    -DWITH_UTILITY_MODULE_mergedisplacements:BOOL=1 \
    -S src/ \
    && make \
    && cp bin/terastitcher bin/teraconverter bin/mergedisplacements \
    src/utils/pyscripts/paraconverter.py src/utils/pyscripts/Parastitcher.py \
    /usr/local/bin \
    && rm -rf /terastitcher

WORKDIR ${HOMEDIR}

# Installing starmap dependencies can be automatically done below as part of "pip install /starmap".
# However, that means every time the starmap code changes, these dependencies will be re-computed,
# re-downloaded, and re-installed.  Since the dependencies change less often than the source code,
# we take advantage of docker's caching of build steps, and install the dependencies early.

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
# psutil pinned by cloud-volume
RUN pip wheel \
    crcmod==1.7 \
    mpi4py==3.0.3 \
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

# Install igneous in order to use its command-line interface.
RUN pip install -e \
    git+https://github.com/deisseroth-lab/igneous.git@674f7819eeb416d6d26008882424e68d28559e12#egg=igneous

RUN pip install --find-links ${HOMEDIR}/wheels \
    crcmod==1.7 \
    mpi4py==3.0.3 \
    psutil==5.4.3 \
    && pip install --find-links ${HOMEDIR}/wheels --requirement /starmap/requirements.txt \
    && rm -rf ${HOMEDIR}/wheels

# Add distributed update with skip_decide_worker feature.
#RUN pip install --upgrade \
#    git+https://github.com/deisseroth-lab/distributed.git@50f05c470137e8c9b4a9c84f36c536a087417d20#egg=distributed

COPY . /starmap/
RUN pip install --no-deps /starmap
