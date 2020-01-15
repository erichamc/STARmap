# Modified from
# https://github.com/dask/dask-docker/blob/417a7ee6ce071052651ff3ff36c59e73ce5506b4/base/Dockerfile

# FROM continuumio/miniconda3:4.7.12

FROM gcr.io/starmap-251322/miniconda:v1

RUN conda install --yes \
    -c conda-forge \
    python-blosc \
    cytoolz \
    dask==2.9.1 \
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

# COPY prepare.sh /usr/bin/prepare.sh

RUN mkdir /opt/app

# ENTRYPOINT ["tini", "-g", "--", "/usr/bin/prepare.sh"]
ENTRYPOINT ["tini", "-g", "--"]
