# Image for cluster workers running STARmap pipeline.

ARG BASE_CONTAINER
FROM $BASE_CONTAINER

LABEL maintainer "Chris Roat <croat@stanford.edu>"

# Needed so that packages installed in /usr/local are easily available.
ENV PATH /usr/local/bin:$PATH

USER root

# Install Ubuntu packages.
RUN apt-get update
RUN DEBIAN_FRONTEND=noninteractive apt-get install -y \
    apt-transport-https \
    curl \
    cuda-10-1 \
    libcudnn7-dev=7.6.5.32-1+cuda10.1 \
    libnvinfer6=6.0.1-1+cuda10.1 \
    libnvinfer-dev=6.0.1-1+cuda10.1 \
    libnvinfer-plugin6=6.0.1-1+cuda10.1 \
    libopenmpi-dev \
    openmpi-bin \
    ssh \
    unzip

# Install Google Cloud SDK
WORKDIR /google_cloud_sdk
RUN echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
RUN curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo apt-key --keyring /usr/share/keyrings/cloud.google.gpg add -
RUN apt-get update && apt-get install -y google-cloud-sdk
RUN apt-get clean

# Install terastitcher
WORKDIR /terastitcher
RUN gsutil cp gs://starmap-prod/source_code/TeraStitcher-portable-1.11.10-Linux.tar.gz .
RUN tar -zxvf TeraStitcher-portable-1.11.10-Linux.tar.gz
RUN mv TeraStitcher-portable-1.11.10-Linux/terastitcher \
    TeraStitcher-portable-1.11.10-Linux/teraconverter \
    TeraStitcher-portable-1.11.10-Linux/mergedisplacements \
    /usr/local/bin
RUN gsutil cp \
    gs://starmap-prod/source_code/Paraconverter2.3.3.py \
    gs://starmap-prod/source_code/Parastitcher3.2.0.pyc \
    /usr/local/bin

ARG PKG_USER
USER $PKG_USER

RUN conda install --yes \
    -c conda-forge \
    cython \
    dask-image==0.2.0 \
    fsspec \
    gcsfs \
    h5py \
    jinja2 \
    numba \
    pyarrow \
    pyopencl==2019.1.2 \
    scikit-image==0.16.2 \
    scipy==1.4.1 \
    silx==0.12.0 \
    trackpy \
    zarr

# Cleanup conda
RUN conda clean -tipsy \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

RUN pip install \
    cloud-volume==1.4.0 \
    cupy-cuda101 \
    edt \
    flowdec[tf_gpu]==1.1.0 \
    mahotas \
    tables \
    tensorflow-gpu==2.1.0 \
    tinybrain

# This should generate a thin docker layer with the up-to-date app code.
ARG FINAL_DIR
WORKDIR $FINAL_DIR

COPY starmap2 starmap2/
RUN pip install -e starmap2
