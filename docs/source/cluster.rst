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

gcloud login
------------

The commands to setup the cluster require logging into a Google Cloud Project,
and seeting up some basic permissions.  The docker authentication below
allows you to push images to the internal docker repository -- use the location
you are planning to launch the cluster.

```shell
gcloud auth login
gcloud auth application-default Login
# Modify us-central1 to be your location
gcloud auth configure-docker us-central1-docker.pkg.dev
```

Domain Name
------------

The cluster runs external facing applications for the data portal, jupyterhub, and
Neuroglancer data viewer.  For ease of navigation, these are given URLs of
the form ``{app}.{cluster_name}.{domain}``, e.g. ``jhub.starmap-20210615.dlab.science``.
Multiple independent clusters can be run under the same project by using unique
cluster names.

Currently, the domain needs to be purchased (or transferred) to `Google Domains`_, as
the cluster setup uses Google Cloud DNS to connect the applications to the domain name.

.. _Google Domains: https://domains.google.com/


Amazon Web Services
-------------------

The AWS Simple Queue System is used for managing some cluster tasks.  Credentials
(``AWS_ACCESS_KEY_ID`` and ``AWS_SECRET_ACCESS_KEY``) for an IAM user with the ability to
create and use SQS are required.


Google Authentication
---------------------

Two OAuth Client IDs are used in the cluster: one for one for portal & jupyterhub login,
and one for Neuroglancer authentication.  To create the clients ids, visit to the Google
Cloud Platform console for your project, go to "APIs & Services" > "Credentials",
click "Create Credentials", and select "OAuth client id".
Each id will be for a "Web application".


Website login
~~~~~~~~~~~~~

For website login, give the name "StarMap" and add 2 Authorized Javascript origins
for each cluster you create:

- ``https://data.{cluster_name}.{domain}``
- ``https://jhub.{cluster_name}.{domain}``

and 2 Authorized redirect URIs for each cluster you create:

- ``https://jhub.{cluster_name}.{domain}/hub/oauth_callback``
- ``https://data.{cluster_name}.{domain}/login/google/authorized``

Note the client id and client secret.  You will need these later when deploying
the cluster.

Neuroglancer authentication
~~~~~~~~~~~~~~~~~~~~~~~~~~~

For the Neuroglancer authentication, give the name "Neuroglancer Auth" and add
an Authorized redirect URI:

- ``https://starmap-251322.appspot.com/auth_redirect``

Download the JSON credentials file, which will be used later when starting up
the Neuroglancer Authorization Server.


Neuroglancer Authentication Server
----------------------------------

The `NGAuth Server`_ document describes how to set up the server.  Some of
the steps will be done by Terraformer, so only steps 2-6 & 8 should be necessary.
For credentials, use the JSON file downloaded in Neuroglancer authenticaion
above.  For the allowed origins pattern, carefully setup your pattern.  As an
example, the pattern used for clusters on the ``dlab.science`` domain with
naming patterns of ``starmap-<XYZ>`` is::

   ^((http://localhost(|:[0-9]+))|(https://viewer\.starmap(-[^\W_]+)?\.dlab\.science))$


.. _NGAuth Server: https://github.com/google/neuroglancer/tree/master/ngauth_server

Terraform Remote State
----------------------

Terraform's current state is stored in a GCS remote backend.  To create
a bucket for storing the state, with object versioning turned on, do:

.. code-block:: bash

   gsutil mb gs://<bucket-name>
   gsutil versioning set on gs://<bucket-name>

This bucket name will need to be used in the terraform remote state
specifications.


Authorization
=============

Google accounts are used to provide:

- Read access to raw and processed data in GCS buckets
- Login to Data Portal
- Login to JupyterHub
- Neuroglancer authentication for viewing data

The list of accounts are specified in the terraform variable ``allowed_users``.
Admin privileges to the GCS Buckets and JupyterHub portal can be given
to a subet of accounts by specifying them instead in the variable
``admin_users``.  Note that any Google Account, including Google Workspaces,
can be used -- be sure to always include the domain (i.e. user@stanford.edu
or user@gmail.com).


Deployment
==========

Cluster management is done using Terraform.  Code is containerized using
Docker containers.  See the section on :doc:`Docker Containers <../docker-containers>`
for details on creating docker containers.

The Terraform_ configuration is under the ``infrastructure`` directory of
the github repo.  Because of the way Terraform interacts with Kubernetes,
the deployment needs to be done in two stages.  The configuration for
each stage is stored in separate sub-directories:

- ``infrastructure/cluster`` for deploying the underlying network, DNS, database, and machines.
- ``infrastructure/apps`` for deploying the high-level apps via Google Cloud Run or Helm/Kubernetes.

Configuration
-------------

For each of the two stages in deployment, a set of configuration variables
needs to be set.  This variables include the domain name, cluster name, cluster location,
authorized users, AWS keys, data bucket, oauth client ids, etc.  The
non-sensitive information is stored in ``terraform.tfvars``, and can be checked
into a code repository.  Sensitive information like oauth ids and passwords
are kept separately in files with a neame like ``*.auto.tfvars`` and are not
checked into a code repository.


Creating/Updating Cluster
-------------------------

Once the Terraform configuration variables are set, deploying a cluster is as simple
as running a few commands.  These commands can take 10-20 minutes to run during
initial cluster setup.  To later make a change to the cluster, simply update the
variables in the relevant subdirectory, and rerun the apply command.

.. code-block:: bash

   cd infrastructure/cluster
   terraform init   # only necessary during creation
   terraform apply  # answer yes if changes look OK

   cd infrastructure/apps
   terraform init   # only necessary during creation
   terraform apply  # answer yes if changes look OK

**Note!!!** Major cluster updates may destroy the apps.  Therefore, make sure
to destroy any apps prior to major cluster updates; and then re-apply the apps
after the cluster updates.

.. _Terraform: https://www.terraform.io/
.. _ZeroToJupyterHub Authentication: https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html
