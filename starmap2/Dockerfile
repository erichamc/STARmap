FROM continuumio/miniconda3:4.7.12

RUN conda install --yes \
    -c conda-forge \
    python-blosc \
    cytoolz \
    dask==2.9.0 \
    lz4 \
    nomkl \
    numpy==1.17.3 \
    pandas==0.25.2 \
    tini==0.18.0 \
    && conda clean -tipsy \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

COPY prepare.sh /usr/bin/prepare.sh

RUN mkdir /opt/app

ENTRYPOINT ["tini", "-g", "--", "/usr/bin/prepare.sh"]


# # Image for cluster workers running STARmap pipeline.
# # Based partly on these images
# #  - https://github.com/dask/dask-docker (based on Miniconda3)

# # Based on Ubuntu linux distribution, but with nvidia and cuda libraries setup.
# FROM nvidia/cuda:10.0-cudnn7-runtime-ubuntu18.04

# LABEL maintainer "Chris Roat <croat@stanford.edu>"

# # Needed to set this in order to install packages below.
# ENV LANG=C.UTF-8 LC_ALL=C.UTF-8

# # Needed so that packages installed in /usr/local are easily available.
# ENV PATH /usr/local/bin:/opt/conda/bin:$PATH

# # Install Ubuntu packages.
# RUN apt-get update --fix-missing && apt-get upgrade -y
# RUN DEBIAN_FRONTEND=noninteractive apt-get install -y \
#     apt-transport-https \
#     bzip2 \
#     ca-certificates \
#     curl \
#     cuda-10-0 \
#     git \
#     libxext6 \
#     libglib2.0-0 \
#     libopenmpi-dev \
#     libsm6 \
#     libxrender1 \
#     mercurial \
#     openmpi-bin \
#     python-pip \
#     python3-pip \
#     ssh \
#     subversion \
#     unzip \
#     wget
# RUN apt-get clean

# # Install Miniconda3
# RUN wget --quiet https://repo.anaconda.com/miniconda/Miniconda3-4.7.12-Linux-x86_64.sh -O ~/miniconda.sh && \
#     /bin/bash ~/miniconda.sh -b -p /opt/conda && \
#     rm ~/miniconda.sh && \
#     /opt/conda/bin/conda clean -tipsy && \
#     ln -s /opt/conda/etc/profile.d/conda.sh /etc/profile.d/conda.sh && \
#     echo ". /opt/conda/etc/profile.d/conda.sh" >> ~/.bashrc && \
#     echo "conda activate base" >> ~/.bashrc && \
#     find /opt/conda/ -follow -type f -name '*.a' -delete && \
#     find /opt/conda/ -follow -type f -name '*.js.map' -delete && \
#     /opt/conda/bin/conda clean -afy

# # Install Google Cloud SDK
# WORKDIR /google_cloud_sdk
# RUN echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
# RUN curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo apt-key --keyring /usr/share/keyrings/cloud.google.gpg add -
# RUN apt-get update && apt-get install -y google-cloud-sdk

# # Install terastitcher
# WORKDIR /terastitcher
# RUN gsutil cp gs://starmap-prod/source_code/TeraStitcher-portable-1.11.10-Linux.tar.gz .
# RUN tar -zxvf TeraStitcher-portable-1.11.10-Linux.tar.gz
# RUN mv TeraStitcher-portable-1.11.10-Linux/terastitcher \
#     TeraStitcher-portable-1.11.10-Linux/teraconverter \
#     TeraStitcher-portable-1.11.10-Linux/mergedisplacements \
#     /usr/local/bin
# RUN gsutil cp \
#     gs://starmap-prod/source_code/Paraconverter2.3.3.py \
#     gs://starmap-prod/source_code/Parastitcher3.2.0.pyc \
#     /usr/local/bin

# # Install environment
# COPY ./environment.yml /deps/
# RUN conda env update --name=base -f /deps/environment.yml

# # Cleanup conada
# RUN conda clean -tipsy \
#     && find /opt/conda/ -type f,l -name '*.a' -delete \
#     && find /opt/conda/ -type f,l -name '*.pyc' -delete \
#     && find /opt/conda/ -type f,l -name '*.js.map' -delete \
#     #&& find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
#     && rm -rf /opt/conda/pkgs

# # This should generate a thin docker layer with the up-to-date app code.
# COPY . /starmap2/
# RUN pip install -e /starmap2

# WORKDIR /dask-worker

# ENTRYPOINT ["tini", "--"]
