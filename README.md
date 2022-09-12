# STARmap

STARmap processing pipeline for at-scale data.

## Overview

Top-level:

1. `docs`: Directory containing files for generating full documentation using [Sphinx](https://www.sphinx-doc.org/)
1. `frontend`: Directory with [Flask](https://flask.palletsprojects.com/) application used to access data and setup
   pipeline parameters.
1. `infrastructure`: [Terraform](https://www.terraform.io/) configuration for GKE cluster, storage, and Kubernetes
   applications.
1. `starmap`: Python package containing image algorithm libraries and [DataJoint](https://datajoint.io/) pipeline
   runners.
1. `viewer`: Docker deployment built from a [git submodule](https://git-scm.com/book/en/v2/Git-Tools-Submodules) of
   [Neuroglancer](https://github.com/google/neuroglancer). Used for viewing volumetric data.
1. `notebooks`: Possibly useful python notebooks.

For details, documentation is with the [docs](docs) directory.
