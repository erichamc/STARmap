#!/bin/bash

# Creates a requirements.txt file from a Pipfile.lock file.
#
# Uses '-r' flag to output pip requirements.txt file, but removes the
# line "-e .", which corresponds to the editable starmap install.  Thus,
# the requirements file specifies only the starmap dependencies, and
# not starmap itself.

# Dumps lock file in requirements format.
pipenv lock -r | grep -v "-e \." > requirements.txt
