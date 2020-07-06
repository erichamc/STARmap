ARG BASE_CONTAINER
FROM ${BASE_CONTAINER} AS base

LABEL maintainer="Chris Roat <croat@stanford.edu>"

USER root
# If building a notebook, install as $NB_USER in $HOME, else install as root in /root.
ENV USER_INSTALL=${NB_USER:-root}
ENV HOMEDIR=${HOME:-/root}

# TODO: Do we need to pin cublas or other cuda libaries?
# Pin cublas libraries as mentioned in this issues, which avoids a memory error.
#   https://github.com/tensorflow/tensorflow/issues/30602
#   https://github.com/tensorflow/tensorflow/issues/9489#issuecomment-562394257

RUN apt-get update \
    && apt-get install -yq --no-install-recommends \
    curl \
    libnvinfer6=6.0.1-1+cuda10.1 \
    libnvinfer-plugin6=6.0.1-1+cuda10.1 \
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
    && mv TeraStitcher-portable-1.11.10-Linux/terastitcher \
    TeraStitcher-portable-1.11.10-Linux/teraconverter \
    TeraStitcher-portable-1.11.10-Linux/mergedisplacements \
    /usr/local/bin \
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

# Build dependencies located from Dockerfiles in the nvidia devel area:
# https://gitlab.com/nvidia/container-images/cuda/-/tree/master/dist/ubuntu18.04/10.1/devel
# cublas version and cuda version must be the same as in
# https://gitlab.com/nvidia/container-images/cuda/-/tree/master/dist/ubuntu18.04/10.1
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
    g++ \
    libopenmpi-dev \
    cuda-nvml-dev-$CUDA_PKG_VERSION \
    cuda-command-line-tools-$CUDA_PKG_VERSION \
    cuda-libraries-dev-$CUDA_PKG_VERSION \
    cuda-minimal-build-$CUDA_PKG_VERSION \
    libnccl-dev=$NCCL_VERSION-1+cuda10.1 \
    libcublas-dev=10.2.1.243-1 \
    libcudnn7-dev=$CUDNN_VERSION-1+cuda10.1 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
ENV LIBRARY_PATH /usr/local/cuda/lib64/stubs

USER $USER_INSTALL
RUN mkdir ${HOMEDIR}/wheels
WORKDIR ${HOMEDIR}/wheels

# Do this as a separate layer, as it takes a long time to build.
RUN pip wheel cupy==7.5.0

# for some reason, cupy-cuda101 won't install directly with pip, as it thinks cuda is setup incorrectly.
# kimimaro may not have had wheels built, so build here.
RUN pip wheel \
    cloud-volume==1.18.1 \
    fast_upfirdn==0.4 \
    kimimaro==1.6.0 \
    mpi4py==3.0.3 \
    numcodecs==0.6.4 \
    "git+https://github.com/deisseroth-lab/cupyimg.git@607bd8d6d569a4e4e22e2cd2885aeeeb23b51bda" \
    "git+https://github.com/seung-lab/igneous.git@cf4a5c64e70ec1f5c05adac62f037219f8d0e9b7#egg=igneous"

RUN pip wheel \
    "git+https://github.com/chrisroat/neuroglancer.git@8e8b124be635cab64ae015af25354afc15e8aef9#egg=neuroglancer&subdirectory=python"

###############################################################
# Install final deps using wheels out of wheel_builder stage  #
###############################################################

FROM base AS starmap

COPY --from=wheel_builder ${HOMEDIR}/wheels ${HOMEDIR}/wheels

USER $USER_INSTALL

ENV PIP_NO_CACHE_DIR=1

# The following matches and should be kept in sync with `install_requires` in
# starmap's setup.py, except for the following packages which were installed in
# earlier build stages: dask, numpy, pandas.

RUN pip install tensorflow-gpu==2.1.0

RUN pip install --find-links ${HOMEDIR}/wheels \
    csaps==0.11.0 \
    cython==0.29.20 \
    dask-image==0.3.0 \
    datajoint==0.12.6 \
    flowdec[tf_gpu]==1.1.0 \
    fsspec==0.7.4 \
    gcsfs==0.6.1 \
    h5py==2.10.0 \
    imagecodecs==2020.2.18 \
    mahotas==1.4.10 \
    mxnet-cu101mkl==1.6.0 \
    natsort==7.0.1 \
    numba==0.48.0 \
    opencv-python==4.2.0.34 \
    pyarrow===0.16.0 \
    pymysql==0.9.3 \
    scikit-image==0.17.2 \
    scipy==1.4.1 \
    tables==3.6.1 \
    task-queue==1.0.0 \
    tifffile==2020.2.16 \
    tornado==6.0.4 \
    trackpy==0.4.2 \
    xarray==0.15.1 \
    zarr==2.4.0 \
    cloud-volume==1.18.1 \
    cupy==7.5.0 \
    fast_upfirdn==0.4 \
    kimimaro==1.6.0 \
    mpi4py==3.0.3 \
    numcodecs==0.6.4 \
    cupyimg==0.1.dev0 \
    neuroglancer==2.6 \
    igneous==0.0.1.dev336

RUN pip install \
    "git+https://github.com/deisseroth-lab/dask-gateway.git@21a71d612b647d45ccb5586fe5cb4755beb2c354#egg=dask-gateway&subdirectory=dask-gateway"

RUN pip install \
    "git+https://github.com/deisseroth-lab/cellpose.git@a7cf7d3291b8291eed7e34c8825df5bb2ff0205f"


USER root
RUN rm -rf ${HOMEDIR}/wheels
USER $USER_INSTALL

COPY . /starmap/
RUN pip install /starmap[mysql,gpu]
