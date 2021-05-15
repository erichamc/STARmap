################################################################################################################################
# From https://github.com/ContinuumIO/docker-images/blob/f145ec86a6543fa28812d5ed947edf3443d8a88a/miniconda3/debian/Dockerfile #
################################################################################################################################

FROM nvidia/cuda:10.1-devel-ubuntu18.04 AS miniconda

LABEL MAINTAINER="croat@stanford.edu"

ENV LANG=C.UTF-8 LC_ALL=C.UTF-8

RUN apt-get update -q && \
    apt-get install -q -y \
    bzip2 \
    ca-certificates \
    git \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    mercurial \
    subversion \
    wget \
    && apt-get clean

ENV PATH /opt/conda/bin:$PATH

CMD [ "/bin/bash" ]

# Leave these args here to better use the Docker build cache
ARG CONDA_VERSION=py38_4.9.2
ARG CONDA_MD5=122c8c9beb51e124ab32a0fa6426c656

RUN wget --quiet https://repo.anaconda.com/miniconda/Miniconda3-${CONDA_VERSION}-Linux-x86_64.sh -O miniconda.sh && \
    echo "${CONDA_MD5}  miniconda.sh" > miniconda.md5 && \
    if ! md5sum --status -c miniconda.md5; then exit 1; fi && \
    mkdir -p /opt && \
    sh miniconda.sh -b -p /opt/conda && \
    rm miniconda.sh miniconda.md5 && \
    ln -s /opt/conda/etc/profile.d/conda.sh /etc/profile.d/conda.sh && \
    echo ". /opt/conda/etc/profile.d/conda.sh" >> ~/.bashrc && \
    echo "conda activate base" >> ~/.bashrc && \
    find /opt/conda/ -follow -type f -name '*.a' -delete && \
    find /opt/conda/ -follow -type f -name '*.js.map' -delete && \
    /opt/conda/bin/conda clean -afy

##########################################################################################################
# From https://github.com/dask/dask-docker/blob/eaa153642cf2e4e4d96bb673429efcdd08421758/base/Dockerfile #
##########################################################################################################

FROM miniconda AS dask_worker

RUN conda install --yes \
    -c conda-forge \
    python=3.8.10 \
    python-blosc==1.10.2 \
    cytoolz==0.11.0 \
    dask==2021.5.0 \
    distributed==2021.5.0 \
    lz4==3.1.3 \
    nomkl==1.0 \
    numpy==1.20.2 \
    pandas==1.2.3 \
    tini==0.18.0 \
    jupyter-server-proxy=3.0.2 \
    && conda clean -tipsy \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

COPY prepare.sh /usr/bin/prepare.sh

RUN mkdir /opt/app

ENTRYPOINT ["tini", "-g", "--", "/usr/bin/prepare.sh"]
