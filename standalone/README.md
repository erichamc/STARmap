# StandAlone STARmap Pipeline

This directory contains an example of running the STARmap pipeline as a single python script.  This
is the simple single python script.  This is the simplest way to run the pipeline, as it requires no
additional dependencies or external resources.  Fields of view are processed sequentially via
looping.

Executing a standalone script means that provenance (book-keeping), retries, and cluster
management needs to be handled manually.  As an example of what is needed, the script
shows how to re-use deconvolved images from earlier processing when re-running the pipeline.

## Local execution

To setup your environment:

```sh
cd standalone
pipenv install  # Only needs to be done the first time
pipenv shell
```

To run the pipeline:

```sh
python run.py --param_file=../params/example_params.yaml --fov 45 46
```

## Cluster execution

Need instructions for Docker packaging, setting up cluster, and deploying.
