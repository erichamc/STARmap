**********
JupyterHub
**********

If you need access to Google Cloud, you can authenticate in a terminal
using the following command.  Using ``--update-adc`` allows python
libraries to authenticate; without it, only the ``gcloud`` and ``gsutil``
commands would be authenticated.

.. code-block:: bash

    gcloud auth login --update-adc --project=${GOOGLE_CLOUD_PROJECT}
