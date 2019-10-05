# Image for cluster workers running datajoint pipeline for STARmap.

# Based on Ubuntu linux distribution.
FROM ubuntu:18.04
MAINTAINER Chris Roat <croat@stanford.edu>

# Needed so that packages installed in /usr/local are easily available.
ENV PATH /usr/local/bin:$PATH

# Needed to set this in order to install packages below.
# Might be only needed when building on MacOS.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

# Install basic python+pipenv environment.
RUN apt-get update
RUN apt-get install -y python3-pip python3.7
RUN python3.7 -m pip install --upgrade pip pipenv setuptools

# The next stanza is not technically needed, since the setup.py
# call below will install dependencies.  However, it greatly
# speeds up Dockerfile creation because it will be cached.
# The setup.py command cannot be cached because it is called
# after the `ADD ./starmap /starmap` command, which is often
# changing.
COPY ./Pipfile ./Pipfile.lock /
WORKDIR /
RUN pipenv --python 3.7 install --deploy --system

ADD . /app
WORKDIR /app
RUN python3.7 setup.py install
