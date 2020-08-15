################################################################################################################################
# From https://github.com/ContinuumIO/docker-images/blob/aac2592c2329740989fe8c67db6980414475a353/miniconda3/debian/Dockerfile #
################################################################################################################################

FROM nvidia/cuda:10.1-cudnn7-runtime-ubuntu18.04 AS miniconda

ENV LANG=C.UTF-8 LC_ALL=C.UTF-8
ENV PATH /opt/conda/bin:$PATH

RUN apt-get update --fix-missing && \
    apt-get install -y wget bzip2 ca-certificates libglib2.0-0 libxext6 libsm6 libxrender1 git mercurial subversion && \
    apt-get clean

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

CMD [ "/bin/bash" ]

##########################################################################################################
# From https://github.com/dask/dask-docker/blob/f38420e78f4e58788ac355d4b37bc49b963160f1/base/Dockerfile #
##########################################################################################################

FROM miniconda AS dask_worker

# pyyaml installed without pinning is older and cannot be uninstalled in later stages because of how
# it is packaged.
# https://github.com/yaml/pyyaml/issues/349
RUN conda install --yes \
    -c conda-forge \
    python=3.7.8 \
    python-blosc \
    cytoolz \
    dask==2.23.0 \
    distributed==2.23.0 \
    lz4 \
    nomkl \
    numpy==1.18.5 \
    pandas==1.1.0 \
    pyyaml==5.3.1 \
    tini==0.18.0 \
    jupyter-server-proxy=1.5.0 \
    && conda clean -tipsy \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

COPY prepare.sh /usr/bin/prepare.sh

RUN mkdir /opt/app

ENTRYPOINT ["tini", "-g", "--", "/usr/bin/prepare.sh"]
