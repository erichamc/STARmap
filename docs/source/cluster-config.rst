========================
First Time Configuration
========================

Install
-------

- `Python`_ v3.8
- `Pipenv`_ 2020.8.13
- `Google Cloud SDK`_ v300 (newer versions of SDK my not work properly with docker-compose)
- `Docker`_ v19
- `Docker Compose`_ v1.27
- `Helm`_ v3

Configure helm to access the necessary repositories:

.. code-block:: bash

    helm repo add dask https://helm.dask.org/
    helm repo update

There is ongoing work to have docker play well with GPUs.  At the present time,
the following is needed to launch the StarMap workers or notebook locally and use
your computer's GPU:

.. code-block:: base

    $ cat /etc/docker/daemon.json
    {
        "runtimes": {
            "nvidia": {
                "path": "nvidia-container-runtime",
                "runtimeArgs": []
            }
        }
    }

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
secrets into the `echo` commands. **If this is not the first time** creating a secret substitute
``versions add`` for ``create --replication-policy=automatic``.

Cluster Production Credentials
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: bash

    gcloud secrets create --replication-policy=automatic starmap-prod-key --data-file=/PATH/TO/KEY.json



Frontend security
~~~~~~~~~~~~~~~~~

.. code-block:: bash

    echo -n "$(openssl rand -hex 32)" | gcloud secrets create --replication-policy=automatic frontend-secret-key --data-file=-


JupyterHub security
~~~~~~~~~~~~~~~~~~~

.. code-block:: bash

    echo -n "$(openssl rand -hex 32)" | gcloud secrets create --replication-policy=automatic jhub-token --data-file=-


Sign-in
~~~~~~~

Sign-in is done separately for the frontend and for the JupyterHub (TODO: unify logins!).
For sign-in to the JupyterHub cluster and StarMap frontend via OAuth, a client id and client secret are needed - see
`ZeroToJupyterHub Authentication`_.   If the OAuth provider allows multiple redirect urls (like Google),
the same credentials can be used on the frontend and jhub.  If only a single redirect url is allowed (like GitHub),
and two different sets of credentials are needed.  The callback paths on your hostname are:

- JupterHub: ``/hub/oauth_callback``
- Frontend: ``/login/github/authorized`` (GitHub) and ``/login/google/authorized`` (Google)

The allowed user names need to be setup in the ``cluster/jupterhub_prod.yml`` and ``frontent/main.py`` configuration.


.. code-block:: bash

    echo -n "[JHUB_CLIENT_ID]" | gcloud secrets create --replication-policy=automatic jhub-client-id --data-file=-
    echo -n "[JHUB_CLIENT_SECRET]" | gcloud secrets create --replication-policy=automatic jhub-client-secret --data-file=-

    echo -n "[FRONTEND_CLIENT_ID]" | gcloud secrets create --replication-policy=automatic frontend-client-id --data-file=-
    echo -n "[FRONTEND_CLIENT_SECRET]" | gcloud secrets create --replication-policy=automatic frontend-client-secret --data-file=-

AWS SQS Queue
~~~~~~~~~~~~~

.. code-block:: bash

    echo -n "[AWS_ACCESS_KEY_ID]" | gcloud secrets create --replication-policy=automatic aws-access-key-id --data-file=-
    echo -n "[AWS_SECRET_ACCESS_KEY]" | gcloud secrets create --replication-policy=automatic aws-secret-access-key --data-file=-


.. _Python: https://www.python.org/
.. _Pipenv: https://docs.pipenv.org/
.. _Google Cloud SDK: https://cloud.google.com/sdk/
.. _Docker: https://www.docker.com/
.. _Docker Compose: https://docs.docker.com/compose/
.. _Helm: https://helm.sh/
.. _ZeroToJupyterHub Authentication: https://zero-to-jupyterhub.readthedocs.io/en/latest/administrator/authentication.html
