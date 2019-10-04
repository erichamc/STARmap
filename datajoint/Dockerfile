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
RUN pip3 install --upgrade pip pipenv

# Install python packages system-wide (no virtualenv)
WORKDIR /deps
ADD ./deps /deps
RUN pipenv install --deploy --system

# Install main pipeline application, and off we go.
WORKDIR /app
ADD ./app /app
CMD ["python3", "run.py"]
