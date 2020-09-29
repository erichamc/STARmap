******************
Cluster Management
******************

First Time Configuration
========================

Install
-------

- `Google Cloud SDK`_
- Docker_
- Helm_

Create Google Cloud Database
----------------------------


Create AWS SQS Queue
--------------------


Google Project
--------------

Create a Google Cloud Project and enable billing.

Enable the following APIs. (Many are automatically enabled.)

- Cloud DNS
- Cloud Functions
- Cloud Monitoring
- Cloud Logging
- Cloud Resource Manager
- Cloud SQL Admin API
- Compute Engine
- Identity and Access Management (IAM)
- Kubernetes Engine
- Secret Manager
- Service Networking
- Stackdriver

Create two service accounts.

- ``starmap-done-file-monitor``
  - Secret Manager Secret Accessor
  - Storage Object Viewer
- ``starmap-prod``
  - Storage Object Viewer on all three data buckets

TODO: Download credentials file.


In order to easily use the command-line for interacting with the cluster:

.. code-block:: bash

    gcloud config configurations create starmap
    gcloud config set account [google-account]
    gcloud config set project [starmap-project-id]
    gcloud config set compute/zone [project-zone]
    gcloud auth configure-docker  # Sets up connection between docker/gcloud



Project-Wide Secrets (One time)
-------------------------------

Secrets are passwords and keys that are needed for pieces of the cluster to communicate.  Most of
these secrets are the same for each cluster, so they are stored in the global Google Secrets Manager.
For ease of use, and not to have config spread in many locations, even non-sensitive config information
is stored in the Secrets Manager.

Secrets can be updated by creating new versions, which is what the commands below show. Substitute the real
secrets into the `echo` commands. **If this is the first time** creating a secret substitute
``create --replication-policy=automatic`` for ``versions add``.

Cluster Production Credentials
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: bash

    gcloud secrets versions add starmap-prod-key --data-file=/PATH/TO/KEY.json


DataJoint Database
~~~~~~~~~~~~~~~~~~

Once a database with a production user (not root) are setup, insert the database connection
information with the following.

.. code-block:: bash

    echo -n "[DJ_HOST]" | gcloud secrets versions add dj-host --data-file=-
    echo -n "[DJ_HOST_PUBLIC]" | gcloud secrets versions add dj-host-public --data-file=-
    echo -n "[DJ_USER]" | gcloud secrets versions add dj-user --data-file=-
    echo -n "[DJ_PASS]" | gcloud secrets versions add dj-pass --data-file=-

Frontend security
~~~~~~~~~~~~~~~~~

.. code-block:: bash

    echo -n "$(openssl rand -hex 32)" | gcloud secrets versions add frontend-secret-key --data-file=-


JupyterHub security
~~~~~~~~~~~~~~~~~~~

.. code-block:: bash

    echo -n "$(openssl rand -hex 32)" | gcloud secrets versions add jhub-token --data-file=-


JupyterHub Signin
~~~~~~~~~~~~~~~~~

For sign-in to the JupyterHub cluster via OAuth (e.g. Stanford sign-in), a client id and client secret are needed, similar
to the `ZeroToJupyterHub Google Auth example`_.  In addition, a domain name is required so that a
an appropriate value for the ``auth.google.callbackUrl`` of ``cluster/jupyterhub.yml``.

.. code-block:: bash

    echo -n "[GOOGLE_CLIENT_ID]" | gcloud secrets versions add google-client-id --data-file=-
    echo -n "[GOOGLE_CLIENT_SECRET]" | gcloud secrets versions add google-client-secret --data-file=-

AWS SQS Queue
~~~~~~~~~~~~~

.. code-block:: bash

    echo -n "[AWS_ACCESS_KEY_ID]" | gcloud secrets versions add aws-access-key-id --data-file=-
    echo -n "[AWS_SECRET_ACCESS_KEY]" | gcloud secrets versions add aws-secret-access-key --data-file=-


Creating a StarMap Viewer Cluster
=================================

The viewer cluster is used to run downsampling jobs for all StarMap clusters, as well as
run the neuroglancer viewer.  It is used by all computational clusters that are created.

TODO: fill this out.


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

Database Initialization
-----------------------

The database initialization needs to be done with the ``starmap``` directory, using the
following command.

.. code-block:: bash

    cd starmap
    pipenv shell
    python starmap/db_create.py --schema=[pipeline-schema]


GKE Cluster
-----------

The commands for creating a new cluster are in the ``cluster`` subdirectory.  In order to run
them, go to that directory and enable its environment with the following:

.. code-block:: bash

    cd cluster
    pipenv shell

The first step in creating a StarMap cluster is to start a Google Kubernetes Engine cluster, which
create pools of machines that can be used the various pieces of software.  Note that this does not
deploy or run anything -- it simply brings up the initial machines.



.. code-block:: bash

    python gke_cluster.py \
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

**IMPORTANT**: The cluster is not yet fully functional, as various IP addresses for the
JupyterHub and Dask Gateway need to be bootstrapped and the apps redeployed.

.. code-block:: bash

    ./k8s_apps.sh




python /starmap/starmap/db_create.py



.. _Google Cloud SDK: https://cloud.google.com/sdk/
.. _Docker: https://www.docker.com/
.. _Helm: https://helm.sh/
.. _ZeroToJupyterHub Google Auth example: https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html#full-example-of-google-oauth2
.. _GKE Dashboard: https://console.cloud.google.com/kubernetes/list
