# Apache Beam STARmap Pipeline

This directory contains an example of running the STARmap pipeline via [Apache
Beam](https://beam.apache.org/). This is very similar to the [standalone directory](../standalone)
version in that it is a single script.  It differs in that it encapsulate the processing into
separate, dependent steps that can be executed in parallel across multiple fields-of-view.

## Local execution

To setup your environment:

```sh
cd apache_beam
pipenv install  # Only needs to be done the first time
pipenv shell
```

To run the pipeline:

```sh
python run.py --param_file=../params/example_params.yaml --fov 45 46
```

## Cluster execution

### Using Dataflow

Running the pipeline at scale is very simple on Google's
[DataFlow](https://cloud.google.com/dataflow/) service. Note that a Dataflow cluster has **no
GPUS**.

```sh
pipenv run python run.py --param_file=../params/example_params.yaml --fov 45 46 --dataflow
```

### Using DataProc/Flink

Need instructions for setting up cluster, bringing up a job service, and deploying.
