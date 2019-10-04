# STARmap

STARmap processing pipeline for at-scale data.

The pipeline can be executed on 3 different runners, each with its own pros and cons.  The shared
processing libraries are in the [common](common) subdirectory, while each runner is in its own
subdirectory.

- [standalone](standalone): The pipeline is defined as a single script that can process one or more
  entire fields of view. In order to scale, a compute cluster needs to be created and managed
  separately. A large dataset can be embarassingly parallelized by deploying the script on each
  cluster machine and assigning  each machine a subset of all the fields of view.

- [apache_beam](apache_beam): With [Apache Beam](https://beam.apache.org/), The pipeline is designed
  as a set of steps that are programmatically chained together to process a single field of fiew.
  Scaling is built-in and accomplished by changing a command-line flag to point the processing to
  the [DataFlow](https://cloud.google.com/dataflow/) service, which is a cluster created and managed
  automagically (a big plus!). Multiple fields of view can be processed simultaneously, as the
  framework will schedule all the steps optimally (handling sharding, merging, and load balancing).
  **Note that DataFlow does not currently support GPUs** for cluster machines.  To use GPUs, cluster
  management needs to be more hands on, likely using a
  [DataProc](https://cloud.google.com/dataproc/) cluster with Beam's [Apache
  Flink](https://flink.apache.org/) runner (not tested yet).

- [datajoint](datajoint): The [DataJoint](https://datajoint.io/) platform defines a pipeline, like
  Apache Beam, as a collection of steps arranged in a graph, this time defined by a database schema:
  database tables are nodes, and foreign keys are directed edges.  Like StandAlone mode, scaling
  needs to be done by providing an independently managed cluster.  This cluster is smarter than in
  stand-alone, and the deployed scripts are stateless: cluster machines greedily consume outstanding
  work by asking the database for a chunk of computation to perform.  Intermediate and output data
  are stored in the database, maintaining a coherent picture of all parameters and processing steps
  that occur (a big plus!).

## Basic Setup

All code is written in python and can be easily run using virtual environments.  The code requires
[python version 3.7](https://www.python.org/downloads/) to be installed, and uses
[pipenv](https://pipenv.kennethreitz.org/en/latest/) for managing dependencies and setting up your
environment.
