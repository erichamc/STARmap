#!/bin/bash

# Runs pipenv lock to regenerate Pipfile.lock
#
# Uses '-r' flag to output pip requirements.txt file, but removes the
# line "-e .", which corresponds to the editable starmap install.  Thus,
# the requirements file specifies only the starmap dependencies, and
# not starmap itself.

pipenv lock -r | grep -v "-e ." > requirements.sh
