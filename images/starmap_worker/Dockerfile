# Modified from
# https://github.com/ContinuumIO/docker-images/blob/5541d565c2682d883475ce6f875114a0ed6714af/miniconda3/debian/Dockerfile
# https://github.com/dask/dask-docker/blob/e6730135d23b4649ca9aba47b985e612d930f008/base/Dockerfile

FROM nvidia/cuda:10.1-cudnn7-runtime-ubuntu18.04

ENV LANG=C.UTF-8 LC_ALL=C.UTF-8
ENV PATH /opt/conda/bin:$PATH
ENV PATH /usr/local/bin:$PATH

ENV DEBIAN_FRONTEND noninteractive
# Pin cuda-related libraries to 10.1 versions
# Pin cublas libraries as mentioned in this issues, which avoids a memory error.
#   https://github.com/tensorflow/tensorflow/issues/30602
#   https://github.com/tensorflow/tensorflow/issues/9489#issuecomment-562394257
RUN apt-get update --fix-missing \
    && apt-get upgrade -y \
    && apt-get install -yq --no-install-recommends \
    sudo \
    wget \
    bzip2 \
    ca-certificates \
    libglib2.0-0 \
    libxext6 \
    libsm6 \
    libxrender1 \
    git \
    apt-transport-https \
    curl \
    cuda-10-1 \
    libcublas10=10.2.1.243-1 \
    libcublas-dev=10.2.1.243-1 \
    libcudnn7-dev=7.6.5.32-1+cuda10.1 \
    libnvinfer6=6.0.1-1+cuda10.1 \
    libnvinfer-dev=6.0.1-1+cuda10.1 \
    libnvinfer-plugin6=6.0.1-1+cuda10.1 \
    libopenmpi-dev \
    openmpi-bin \
    ssh \
    unzip \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Google Cloud SDK
WORKDIR /google_cloud_sdk
RUN echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
RUN curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo apt-key --keyring /usr/share/keyrings/cloud.google.gpg add -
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
    /usr/local/bin

RUN wget --quiet https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -O ~/miniconda.sh && \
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
    tini==0.18.0 \
    python-blosc==1.9.1 \
    cytoolz==0.10.1 \
    lz4==3.0.2 \
    nomkl \
    numpy==1.18.1 \
    pandas==1.0.3 \
    cloudpickle==1.3.0 \
    cupy==7.3.0 \
    cython==0.29.16 \
    dask-image==0.2.0 \
    fsspec==0.7.3 \
    gcsfs==0.6.1 \
    python-graphviz==0.14 \
    h5py==2.10.0 \
    numba==0.48.0 \
    pyarrow===0.16.0 \
    scikit-image==0.16.2 \
    scipy==1.4.1 \
    tornado==5.1.1 \
    trackpy==0.4.2 \
    xarray=0.15.0 \
    zarr==2.4.0

RUN conda install --yes -c conda-forge \
    dask==2.14.0

RUN conda clean -tipsy \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    #    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

RUN pip install \
    csaps==0.11.0 \
    edt==2.0.1 \
    fast_upfirdn==0.2 \
    flowdec[tf_gpu]==1.1.0 \
    imagecodecs==2020.2.18 \
    mahotas==1.4.9 \
    mpi4py==3.0.3 \
    tables==3.6.1 \
    tensorflow-gpu==2.1.0 \
    tifffile==2020.2.16 \
    tinybrain==0.1.1

RUN pip install \
    cloud-volume==1.9.1

RUN pip install \
    git+git://github.com/deisseroth-lab/cupyimg.git@8a6bf19a132d8eb92587cadbf47784f732d1a469#egg=cupyimg

COPY starmap2 /starmap2/
RUN pip install /starmap2

ENTRYPOINT ["tini", "-g", "--"]
CMD [ "/bin/bash" ]

WORKDIR /
