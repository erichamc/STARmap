# Container for serving the STARmap pipeline controller app.

FROM tiangolo/uwsgi-nginx-flask:python3.6

LABEL maintainer "Chris Roat <croat@stanford.edu>"

# Needed to set this in order to install packages below.
ENV LC_ALL C.UTF-8
ENV LANG C.UTF-8

RUN apt-get update && apt-get upgrade -y
RUN apt-get install -y \
    graphviz

WORKDIR /deps
COPY ./Pipfile ./Pipfile.lock /deps/
RUN pipenv --python 3.6 install --deploy --system


COPY ./frontend /app
