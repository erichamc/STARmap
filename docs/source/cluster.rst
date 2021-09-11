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

Terraform Remote State
----------------------

Terraform's current state is stored in a GCS remote backend.  To create
a bucket for storing the state, with object versioning turned on, do:

.. code-block:: bash

   gsutil mb gs://starmap-terraform
   gsutil versioning set on gs://starmap-terraform


Credentials
===========

For technical reasons, sign-in is done separately for the frontend and for the JupyterHub.
Google sign-in is used, which needs a client id and client secret are needed - see
`ZeroToJupyterHub Authentication`_.   Google allows multiple redirect urls,
so the same credentials can be used on the frontend and jhub.
The callback paths on your hostname are:

- JupterHub: ``/hub/oauth_callback``
- Frontend: ``/login/github/authorized`` (GitHub) and ``/login/google/authorized`` (Google)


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
direct access to the database for debugging, their IP address is required.

The needed configuration variables are in ``infrastructure/cluster/variables.tf``
and should be specified in ``infrastructure/cluster/terraform.tfvars``.

Copies of the current configuration are kept in
``gs://starmap-terraform/tfvars/cluster/terraform.tfvars``.

Application Configuration
~~~~~~~~~~~~~~~~~~~~~~~~~

The main application configuration requires the version of the StarMap
docker images that should be used, and the various credentials for
AWS and sign-in.

The needed configuration variables are in ``infrastructure/apps/variables.tf``
and should be specified in ``infrastructure/apps/terraform.tfvars``.

Copies of the current configuration are kept in
``gs://starmap-terraform/tfvars/apps/terraform.tfvars``.


Deploy cluster
==============

Need to have Google credentials in environment.

.. code-block:: bash

   cd infrastructure/cluster
   terraform init
   terraform apply

   cd ../apps
   terraform init
   terraform apply

.. _Terraform: https://www.terraform.io/
.. _ZeroToJupyterHub Authentication: https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html
