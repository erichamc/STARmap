# Modified from
# https://github.com/ContinuumIO/docker-images/blob/8e10242c6d7804a0e991a9d9d758e25b340f4fce/miniconda3/debian/Dockerfile
# https://github.com/dask/dask-docker/blob/417a7ee6ce071052651ff3ff36c59e73ce5506b4/base/Dockerfile

FROM nvidia/cuda:10.1-cudnn7-runtime-ubuntu18.04

ENV LANG=C.UTF-8 LC_ALL=C.UTF-8
ENV PATH /opt/conda/bin:$PATH
ENV PATH /usr/local/bin:$PATH

ENV DEBIAN_FRONTEND noninteractive
RUN apt-get update --fix-missing
RUN apt-get upgrade -y
RUN apt-get install -yq --no-install-recommends sudo
RUN apt-get install -yq --no-install-recommends \
    wget \
    bzip2 \
    ca-certificates
RUN apt-get install -yq --no-install-recommends \
    libglib2.0-0 \
    libxext6 \
    libsm6 \
    libxrender1 \
    git \
    mercurial \
    subversion
RUN apt-get install -yq --no-install-recommends \
    apt-transport-https \
    curl \
    cuda-10-1 \
    emacs \
    libcudnn7-dev=7.6.5.32-1+cuda10.1 \
    libnvinfer6=6.0.1-1+cuda10.1 \
    libnvinfer-dev=6.0.1-1+cuda10.1 \
    libnvinfer-plugin6=6.0.1-1+cuda10.1 \
    libopenmpi-dev \
    openmpi-bin \
    ssh \
    unzip
RUN apt-get clean \
    && rm -rf /var/lib/apt/lists/*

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

RUN wget --quiet https://repo.anaconda.com/miniconda/Miniconda3-4.7.12-Linux-x86_64.sh -O ~/miniconda.sh && \
    /bin/bash ~/miniconda.sh -b -p /opt/conda && \
    rm ~/miniconda.sh && \
    /opt/conda/bin/conda clean -tipsy && \
    ln -s /opt/conda/etc/profile.d/conda.sh /etc/profile.d/conda.sh && \
    echo ". /opt/conda/etc/profile.d/conda.sh" >> ~/.bashrc && \
    echo "conda activate base" >> ~/.bashrc && \
    find /opt/conda/ -follow -type f -name '*.a' -delete && \
    find /opt/conda/ -follow -type f -name '*.js.map' -delete && \
    /opt/conda/bin/conda clean -afy

RUN conda install --yes -c conda-forge \
    tini==0.18.0

# Basic dask install.
RUN conda install --yes -c conda-forge \
    python-blosc \
    cytoolz \
    #    dask==2.9.1 \
    lz4 \
    nomkl \
    numpy==1.17.3 \
    pandas==0.25.2


# Starmap specific libraries.
RUN conda install --yes -c conda-forge \
    cython \
    #   dask-image==0.2.0 \
    fsspec \
    gcsfs \
    graphviz \
    h5py \
    jinja2 \
    numba \
    pyarrow \
    pyopencl==2019.1.2 \
    #    scikit-image==0.16.2 \
    scipy==1.4.1 \
    trackpy \
    zarr
RUN conda clean -tipsy \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    #    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

RUN pip install \
    #    cloud-volume==1.4.0 \
    cupy-cuda101 \
    edt \
    flowdec[tf_gpu]==1.1.0 \
    mahotas \
    opencv-contrib-python-nonfree-headless \
    tables \
    tensorflow-gpu==2.1.0 \
    tinybrain

RUN pip install -e git+https://github.com/chrisroat/dask.git@zarr_delay_metadata#egg=dask
RUN pip install dask-image==0.2.0 scikit-image
RUN pip install -e git+https://github.com/chrisroat/cloud-volume.git@delay_metadata#egg=cloud-volume

COPY starmap2 /starmap2/
RUN pip install /starmap2

ENTRYPOINT ["tini", "-g", "--"]
CMD [ "/bin/bash" ]
