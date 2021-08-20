******************
Cluster Management
******************

Clusters are created on the Google Cloud Platform using Terraform_.
The bulk of the applications run on Kubernetes, which is platform-agnostic.
The lower level setup of the cluster, networking, database, etc. is
Google specific.

Deployment is done in two stages -- the first stage deploys the networking,
database, and underlying cluster.  The second stage deploys the applications:
Neuroglancer viewer, JupyterHub, StarMap runners, Dask Clusters, and
Data Portal.


One Time Setup
==============

Google Authentication
-------------------------------

Google accounts are used to provide:

- Read access to raw and processed data in GCS buckets
- Login to Data Portal
- Login to JupyterHub
- Neuroglancer authentication for viewing data

The list of accounts are specified in the variable ``allowed_users``.
Admin privileges to the GCS Buckets and JupyterHub portal can be given
to a subet of accounts by specifying them instead in the variable
``admin_users``.  Note that any Google Account, including Google Workspaces,
can be used -- be sure to always include the domain (e.g. user@stanford.edu
or user@gmail.com).


Neuroglancer Authentication Server
----------------------------------

The `NGAuth Server`_ document describes how to set up the server.  The steps
around permissions and project creation are already done by Terraformer, so
only steps 2-6 & 8 should be necessary.  As an example of the allowed origins
format for starmap clusters, the pattern is::

   ^((http://localhost(|:[0-9]+))|(https://viewer\.starmap(-[^\W_]+)?\.dlab\.science))$


.. code-block:: bash

   cd viewer/neuroglancer/ngauth_server
   mkdir secrets
   # Enter secrets from steps 3-5 in the secrets subdirectory.
   # Make sure you are authenticated to the cloud project.
   gcloud app create

.. _NGAuth Server: https://github.com/google/neuroglancer/tree/master/ngauth_server


Google APIs
===========

Enable the following APIs, if there are not already activated:

- Cloud DNS
- Cloud Functions
- Cloud Resource Manager
- Cloud Run
- Cloud SQL Admin API
- Compute Engine
- Identity and Access Management (IAM)
- Kubernetes Engine
- Policy Troubleshooter
- Service Networking

DNS Managed zone
================

TODO: Setup global DNS Managed Zone


Credentials
===========

Sign-in is done separately for the frontend and for the JupyterHub (TODO: unify logins!).
For sign-in to the JupyterHub cluster and StarMap frontend via OAuth, a client id and client secret are needed - see
`ZeroToJupyterHub Authentication`_.   If the OAuth provider allows multiple redirect urls (like Google),
the same credentials can be used on the frontend and jhub.  If only a single redirect url is allowed (like GitHub),
and two different sets of credentials are needed.  The callback paths on your hostname are:

- JupterHub: ``/hub/oauth_callback``
- Frontend: ``/login/github/authorized`` (GitHub) and ``/login/google/authorized`` (Google)

The allowed user names need to be setup in the ``cluster/values.yaml`` and ``frontent/main.py`` configuration.

For each system, a pair of CLIENT_ID and CLIENT_SECRET are needed.

TODO: Unify Frontend and JupyterHub under Google Groups


Amazon Web Services
-------------------

The AWS Simple Queue System is used for managing some cluster tasks.  Credentials (AWS_ACCESS_KEY_ID
and AWS_SECRET_ACCESS_KEY) for an IAM user with the ability to create and use SQS are required.


Service accounts
----------------

TODO: Need to automatically provision service accounts for

- Access to Cloud Storage for workers/runners
- Upload data from acquisition computer


Configuration
=============

For each of the two steps in deployment, a ``terraform.tfvars``` file is needed
that holds the configuration data for the cluster.

Cluster Configuration
~~~~~~~~~~~~~~~~~~~~~

The initial cluster configuration requires information about the Google project and
location under which the resources are created.  Additionally, if anyone requires
direct access to the database (say, for debugging), their IP address is required.

File: ``infrastructure/cluster/terraform.tfvars``

Example:

.. code-block:: tf

   cluster_name = "starmap-20210619"
   project = "***"
   cluster_region = "us-central1"
   cluster_zone = "us-central1-f"
   gpu_node_zones = ["us-central1-b", "us-central1-a", "us-central1-f"]
   db_authorized_networks = [
      {
         name  = "debbie's home"
         value = "XX.XX.XX.XX"
      }
   ]


Application Configuration
~~~~~~~~~~~~~~~~~~~~~~~~~

The main application configuration requires the version of the StarMap
docker images that should be used, and the various credentials for
AWS and sign-in.

File: ``infrastructure/apps/terraform.tfvars``

Example:

.. code-block:: tf

   starmap_image_tag = "2021.6.38"

   aws_region            = "us-west-1"
   aws_access_key_id     = "***"
   aws_secret_access_key = "***"

   # GitHub
   frontend_client_id     = "***"
   frontend_client_secret = "***"

   # GitHub
   jhub_client_id     = "***"
   jhub_client_secret = "***"


Deploy cluster
==============

Need to have AWS and Google credentials in environment.

.. code-block:: bash

   cd infrastructure/cluster
   terraform init
   terraform apply

   cd ../apps
   terraform init
   terraform apply

.. _Terraform: https://www.terraform.io/
.. _ZeroToJupyterHub Authentication: https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html
