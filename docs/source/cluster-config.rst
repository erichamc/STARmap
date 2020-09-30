First Time Configuration
========================

Install
-------

- Python_ v3.7
- Pipenv_
- `Google Cloud SDK`_
- Docker_
- `Docker Compose`_ (needs development version)
- Helm_ v3

Configure helm to access the necessary repositories:

.. code-block:: bash

    helm repo add jupyterhub https://jupyterhub.github.io/helm-chart/
    helm repo add dask-gateway https://dask.org/dask-gateway-helm-repo/
    # helm repo add dask https://helm.dask.org/
    helm repo update



Create AWS SQS Queue
--------------------

TODO: Fill out this section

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



Secrets
-------

Secrets are passwords and keys that are needed for pieces of the cluster to communicate. They only
need to be set once. Most of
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


.. _Python: https://www.python.org/
.. _Pipenv: https://docs.pipenv.org/
.. _Google Cloud SDK: https://cloud.google.com/sdk/
.. _Docker: https://www.docker.com/
.. _Docker Compose: https://docs.docker.com/compose/
.. _Helm: https://helm.sh/
.. _ZeroToJupyterHub Google Auth example: https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html#full-example-of-google-oauth2
