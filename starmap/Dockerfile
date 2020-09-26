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
RUN gsutil cp gs://starmap-prod/source_code/TeraStitcher-portable-1.11.10-Linux.tar.gz . \
    && tar -zxvf TeraStitcher-portable-1.11.10-Linux.tar.gz \
    && mv TeraStitcher-portable-1.11.10-Linux/mergedisplacements /usr/local/bin \
    && gsutil cp gs://starmap-prod/source_code/teratools-1.11.10_executables_szbuf-1.tar.gz . \
    && mkdir teratools_patched \
    && tar -zxvf teratools-1.11.10_executables_szbuf-1.tar.gz -C teratools_patched \
    && mv teratools_patched/terastitcher teratools_patched/teraconverter /usr/local/bin \
    && gsutil cp \
    gs://starmap-prod/source_code/paraconverter2_3_4.py \
    gs://starmap-prod/source_code/parastitcher3.2.2.py \
    /usr/local/bin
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

RUN pip wheel \
    crcmod==1.7 \
    fast_upfirdn==0.4 \
    kimimaro==1.7.0 \
    mpi4py==3.0.3 \
    neuroglancer==2.10 \
    numcodecs==0.6.4 \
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
RUN pip install --find-links ${HOMEDIR}/wheels --requirement /starmap/requirements.txt \
    && pip install --find-links ${HOMEDIR}/wheels crcmod==1.7 \
    && rm -rf ${HOMEDIR}/wheels

COPY . /starmap/
RUN pip install --no-deps /starmap

# Apply a patch so that async file systems write in chunks (pipe_file)
# https://github.com/dask/gcsfs/issues/288
# USER root
# RUN apt-get install -y patch
# USER $USER_INSTALL
# RUN patch /opt/conda/lib/python3.7/site-packages/fsspec/mapping.py /starmap/fsspec.mapping.patch
