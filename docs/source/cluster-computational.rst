Creating a StarMap Computational Cluster
========================================

A computational cluster is used for running all the image processing and analysis of a
StarMap dataset.  It also hosts a JupyterHub for interactive inspection of the data
and pipelines.

Multiple computational clusters can be run, and are usually versioned --
each version corresponding to an update to the underlying pipeline.  Each version will
have its own database schema.  The ``schema`` is used to name the cluster.  This should
correspond to a name that defines the StarMap pipeline (a.k.a. schema), which usually
contains a mode (``prod`` or ``test``) and a date. An example is ``--schema=prod_20200929``.

The commands for creating a new cluster are in the ``cluster`` subdirectory.  In order to run
them, go to that directory and enable its environment with the following:

.. code-block:: bash

    cd cluster
    pipenv shell
    pipenv install # Only needs to be done the first time.


GKE Cluster
-----------

The first step in creating a StarMap cluster is to start a Google Kubernetes Engine cluster, which
create pools of machines that can be used the various pieces of software.  Note that this does not
deploy or run anything -- it simply brings up the initial machines.

.. code-block:: bash

    python gke_create_cluster.py \
        --project-id [starmap-project-id] \
        --zone [project-zone] \
        --schema [pipeline-schema] \
        --service_account_cred_file [path-to-creds-file]

It can take 5-10 minutes for the initial provisioning.  Once the cluster is up, it can be viewed in the `GKE Dashboard`_.

The next step is to install some default configuration on the cluster (e.g. NVIDIA driver loader).
This setup is encapsulated in a single command (in the same ``cluster`` subdirectory):

.. code-block:: bash

    ./k8s_cluster.sh

Note that this command will now set the new cluster as your default for any ``kubectl`` commands you
now run.  To change clusters, use

.. code-block:: bash

    # Only needed if changing between clusters (i.e viewer and computational)
    gcloud container clusters get-credentials --zone [cluster-zone] [cluster-name]


Kubernetes Apps
---------------

Using the same schema parameter above, use the following to transfer secrets and configuration from the
global Google Secrets Manager to the new cluster.

.. code-block:: bash

    ./k8s_secrets.sh --schema [pipeline-schema]


Finally, to deploy the applications themselves, use the following command.  This will start a JupyterHub
and Dask Gateway deployments.  This command can also be re-run should any configuration updates be
needed in the yaml files within the cluster subdirectory.

**IMPORTANT**: The cluster will not yet be fully functional, as some IP addresses for the
JupyterHub and Dask Gateway need to be bootstrapped and the apps redeployed.

.. code-block:: bash

    ./k8s_apps.sh --mode prod

.. _GKE Dashboard: https://console.cloud.google.com/kubernetes/list
