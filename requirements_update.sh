#!/bin/bash
#
# Updates dependencies, and then regenerates the requirements.txt and
# licenses.csv file from the Pipfile.lock file.
#
# Uses '-r' flag to output pip requirements.txt file, but removes the
# line "-e .", which corresponds to the editable starmap install.  Thus,
# the requirements file specifies only the starmap dependencies, and
# not starmap itself.
#
# Dumps lock file in requirements format.

set -e

if (( $# != 1 ))
then
  echo "Usage: Please supply a subdirectory as an argument"
  exit 1
fi

subdir=$1
shift

pushd ${subdir}

rm -f Pipfile.lock requirements.txt licenses.csv dep_graph.txt

pipenv --rm || true
pipenv lock
pipenv install --dev
pipenv graph --reverse > dep_graph.txt

pipenv lock --requirements | grep -v "-e \." > requirements.txt
pipenv lock --requirements --dev-only > requirements_dev.txt
pipenv run pip-licenses --from=mixed --format=csv --order=license --with-authors \
     --with-url | grep -v starmap > licenses.csv
