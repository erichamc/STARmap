# Combined from
# https://github.com/jupyter/docker-stacks/blob/d458afffaf230eca7ceb355c04c8a05f7d2ab8e0/base-notebook/Dockerfile
# https://github.com/dask/dask-docker/blob/e6730135d23b4649ca9aba47b985e612d930f008/notebook/Dockerfile

FROM nvidia/cuda:10.1-cudnn7-runtime-ubuntu18.04

ARG NB_USER="jovyan"
ARG NB_UID="1000"
ARG NB_GID="100"

USER root

# Install all OS dependencies for notebook server that starts but lacks all
# features (e.g., download as all possible file formats)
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
    sudo \
    locales \
    fonts-liberation \
    run-one \
    graphviz \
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

RUN echo "en_US.UTF-8 UTF-8" > /etc/locale.gen && \
    locale-gen

# Configure environment
ENV CONDA_DIR=/opt/conda \
    SHELL=/bin/bash \
    NB_USER=$NB_USER \
    NB_UID=$NB_UID \
    NB_GID=$NB_GID \
    LC_ALL=en_US.UTF-8 \
    LANG=en_US.UTF-8 \
    LANGUAGE=en_US.UTF-8
ENV PATH=$CONDA_DIR/bin:$PATH \
    HOME=/home/$NB_USER
ENV PATH /usr/local/bin:$PATH

# Copy a script that we will use to correct permissions after running certain commands
COPY images/starmap_notebook/fix-permissions /usr/local/bin/fix-permissions
RUN chmod a+rx /usr/local/bin/fix-permissions

# Enable prompt color in the skeleton .bashrc before creating the default NB_USER
RUN sed -i 's/^#force_color_prompt=yes/force_color_prompt=yes/' /etc/skel/.bashrc

# Create NB_USER wtih name jovyan user with UID=1000 and in the 'users' group
# and make sure these dirs are writable by the `users` group.
RUN echo "auth requisite pam_deny.so" >> /etc/pam.d/su && \
    sed -i.bak -e 's/^%admin/#%admin/' /etc/sudoers && \
    sed -i.bak -e 's/^%sudo/#%sudo/' /etc/sudoers && \
    useradd -m -s /bin/bash -N -u $NB_UID $NB_USER && \
    mkdir -p $CONDA_DIR && \
    chown $NB_USER:$NB_GID $CONDA_DIR && \
    chmod g+w /etc/passwd && \
    fix-permissions $HOME && \
    fix-permissions $CONDA_DIR

USER $NB_UID
WORKDIR $HOME
ARG PYTHON_VERSION=default

# Setup work directory for backward-compatibility
RUN mkdir /home/$NB_USER/work && \
    fix-permissions /home/$NB_USER

# Install conda as jovyan and check the md5 sum provided on the download site
ENV MINICONDA_VERSION=4.8.2 \
    MINICONDA_MD5=87e77f097f6ebb5127c77662dfc3165e \
    CONDA_VERSION=4.8.2

RUN cd /tmp && \
    wget --quiet https://repo.continuum.io/miniconda/Miniconda3-py37_${MINICONDA_VERSION}-Linux-x86_64.sh && \
    echo "${MINICONDA_MD5} *Miniconda3-py37_${MINICONDA_VERSION}-Linux-x86_64.sh" | md5sum -c - && \
    /bin/bash Miniconda3-py37_${MINICONDA_VERSION}-Linux-x86_64.sh -f -b -p $CONDA_DIR && \
    rm Miniconda3-py37_${MINICONDA_VERSION}-Linux-x86_64.sh && \
    echo "conda ${CONDA_VERSION}" >> $CONDA_DIR/conda-meta/pinned && \
    conda config --system --prepend channels conda-forge && \
    conda config --system --set auto_update_conda false && \
    conda config --system --set show_channel_urls true && \
    conda config --system --set channel_priority strict && \
    if [ ! $PYTHON_VERSION = 'default' ]; then conda install --yes python=$PYTHON_VERSION; fi && \
    conda list python | grep '^python ' | tr -s ' ' | cut -d '.' -f 1,2 | sed 's/$/.*/' >> $CONDA_DIR/conda-meta/pinned && \
    conda install --quiet --yes conda && \
    conda install --quiet --yes pip && \
    conda update --all --quiet --yes && \
    conda clean --all -f -y && \
    rm -rf /home/$NB_USER/.cache/yarn && \
    fix-permissions $CONDA_DIR && \
    fix-permissions /home/$NB_USER

# Install Tini
RUN conda install --quiet --yes 'tini=0.18.0' && \
    conda list tini | grep tini | tr -s ' ' | cut -d ' ' -f 1,2 >> $CONDA_DIR/conda-meta/pinned && \
    conda clean --all -f -y && \
    fix-permissions $CONDA_DIR && \
    fix-permissions /home/$NB_USER

# Install Jupyter Notebook, Lab, and Hub
# Generate a notebook server config
# Cleanup temporary files
# Correct permissions
# Do all this in a single RUN command to avoid duplicating all of the
# files across image layers when the permissions change
RUN conda install --quiet --yes \
    'notebook=6.0.3' \
    'jupyterhub=1.1.0' \
    'jupyterlab=2.0.1' && \
    conda clean --all -f -y && \
    npm cache clean --force && \
    jupyter notebook --generate-config && \
    rm -rf $CONDA_DIR/share/jupyter/lab/staging && \
    rm -rf /home/$NB_USER/.cache/yarn && \
    fix-permissions $CONDA_DIR && \
    fix-permissions /home/$NB_USER

RUN conda install --yes \
    python-blosc==1.9.1 \
    cytoolz==0.10.1 \
    lz4==3.0.2 \
    nomkl \
    numpy==1.18.1 \
    pandas==1.0.3 \
    ipywidgets==7.5.1 \
    dask-labextension==1.0.3 \
    python-graphviz==0.13.2 \
    cloudpickle==1.3.0 \
    cupy==7.3.0 \
    cython==0.29.16 \
    dask-image==0.2.0 \
    fsspec==0.7.3 \
    gcsfs==0.6.1 \
    h5py==2.10.0 \
    numba==0.48.0 \
    pyarrow===0.16.0 \
    scikit-image==0.16.2 \
    scipy==1.4.1 \
    tornado==5.1.1 \
    trackpy==0.4.2 \
    xarray=0.15.0 \
    zarr==2.4.0

RUN conda install --yes \
    dask==2.14.0 \
    dask-kubernetes==0.10.1

RUN pip install \
    csaps==0.11.0 \
    edt==2.0.1 \
    fast_upfirdn==0.2 \
    flowdec[tf_gpu]==1.1.0 \
    imagecodecs==2020.2.18 \
    mahotas==1.4.9 \
    mpi4py==3.0.3 \
    nbgitpuller==0.8.0 \
    tables==3.6.1 \
    tensorflow-gpu==2.1.0 \
    tifffile==2020.2.16 \
    tinybrain==0.1.1

RUN pip install \
    cloud-volume==1.9.1

RUN pip install \
    git+git://github.com/deisseroth-lab/cupyimg.git@8a6bf19a132d8eb92587cadbf47784f732d1a469#egg=cupyimg

RUN jupyter labextension install @jupyter-widgets/jupyterlab-manager dask-labextension@2.0.1

RUN conda clean -tipsy \
    && jupyter lab clean \
    && jlpm cache clean \
    && npm cache clean --force \
    && find /opt/conda/ -type f,l -name '*.a' -delete \
    && find /opt/conda/ -type f,l -name '*.pyc' -delete \
    && find /opt/conda/ -type f,l -name '*.js.map' -delete \
    && find /opt/conda/lib/python*/site-packages/bokeh/server/static -type f,l -name '*.js' -not -name '*.min.js' -delete \
    && rm -rf /opt/conda/pkgs

EXPOSE 8888

# Copy local files as late as possible to avoid cache busting
COPY images/starmap_notebook/start.sh images/starmap_notebook/start-notebook.sh images/starmap_notebook/start-singleuser.sh /usr/local/bin/
COPY images/starmap_notebook/jupyter_notebook_config.py /etc/jupyter/

# Fix permissions on /etc/jupyter as root
USER root
RUN fix-permissions /etc/jupyter/

# Create the /opt/app directory, and assert that Jupyter's NB_UID/NB_GID values
# haven't changed.
RUN mkdir /opt/app \
    && if [ "$NB_UID" != "1000" ] || [ "$NB_GID" != "100" ]; then \
    echo "Jupyter's NB_UID/NB_GID changed, need to update the Dockerfile"; \
    exit 1; \
    fi

# Copy over the example as NB_USER. Unfortuantely we can't use $NB_UID/$NB_GID
# in the `--chown` statement, so we need to hardcode these values.
COPY --chown=1000:100 starmap2/examples/ /home/$NB_USER/examples

USER $NB_UID

COPY starmap2 /starmap2/
RUN pip install /starmap2

ENTRYPOINT ["tini", "--"]
CMD ["start.sh", "jupyter", "lab"]
