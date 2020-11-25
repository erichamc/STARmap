Creating a StarMap Viewer Cluster
=================================

The viewer cluster runs neuroglancer to view StarMap data.  It also runs downsampling
jobs to create the viewable image pyramids at different scalings (for zooming in/out).
It can be used by multiple computational clusters (next section).  While cost is a
main factor in running computation clusters, it is useful to create the viewer cluster
in a region close to the end-users who will be viewing the data.

The commands for creating the viewer cluster are in the ``downsample`` subdirectory.  In order to run
them, go to that directory and enable its environment with the following:

.. code-block:: bash

    cd downsample
    pipenv shell
    pipenv install # Only needs to be done the first time.


The first step in creating a cluster is to start a Google Kubernetes Engine cluster, which
create pools of machines that can be used the various pieces of software.  Note that this does not
deploy or run anything -- it simply brings up the initial machines.

.. code-block:: bash

    python gke_create_cluster.py \
        --project-id [starmap-project-id] \
        --zone [project-zone] \
        --schema [pipeline-schema] \
        --service_account_cred_file [path-to-creds-file]

It can take 5-10 minutes for the initial provisioning.  Once the cluster is up, it can be viewed in the
`GKE Dashboard`_.  Note that this command will now set the new cluster as your default for any ``kubectl``
commands you now run.  To change clusters, use

.. code-block:: bash

    gcloud container clusters get-credentials --zone [cluster-zone] [cluster-name]


The next step is to install the cluster configuration and deploy the downsampling jobs:

.. code-block:: bash

    ./k8s.sh

.. _GKE Dashboard: https://console.cloud.google.com/kubernetes/list
