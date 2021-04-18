StarMap Cluster Database
========================

Create Google Cloud Database
----------------------------

#. Create a `Google MySQL`_ instance

   - MySQL 5.7
   - us-central1-f (same region as data)
   - Whitelist IP addresses for public connection

#. Add MySQL user

   - Use command-line (creating from cloud console gives root priveleges)
   - Add user ``starmap-prod`` that can create any database starting with ``prod``
   - ``CREATE USER 'starmap-prod'@'%' IDENTIFIED BY '<SECRET-PASSWORD>';``
   - ``GRANT ALL PRIVILEGES ON`prod\_%`.* TO 'starmap-prod'@'%';``
   - Add user ``starmap-dev`` that can create any database starting with ``dev``
   - ``CREATE USER 'starmap-dev'@'%' IDENTIFIED BY '<SECRET-PASSWORD2>';``
   - ``GRANT ALL PRIVILEGES ON`dev\_%`.* TO 'starmap-dev'@'%';``

#. Enable external IP to access from work/home.

   - Find the IP address (or IP address range) of any machines that will need access. To find your current machine's IP
     address, you can `Google Whats My Ip`_
   - Enter IP addresses to ``Connections > Connectivity`` and select ``Add network`` under the `Public IP` section. Make
     sure to press the ``Save`` button.

#. Use private IP for intra-cluster communication

   - Go to ``Connections > Connectivity`` and setup a ``Private IP``.
   - Add it to the :ref:`Secrets`

#. Update database flags to be amenable for use with datajoint.

   - `gcloud sql instances patch <instance_name> --flags-file cluster/google_cloud_sql_flags.yaml`

Database Secrets
----------------

Once a database with a production user are setup, insert the database connection
information with the following.

.. code-block:: bash

    echo -n "[DJ_HOST]" | gcloud secrets versions add dj-host --data-file=-
    echo -n "[DJ_HOST_PUBLIC]" | gcloud secrets versions add dj-host-public --data-file=-
    echo -n "[DJ_USER]" | gcloud secrets versions add dj-user --data-file=-
    echo -n "[DJ_PASS]" | gcloud secrets versions add dj-pass --data-file=-


Database Initialization
-----------------------

The database initialization needs to be done with the ``starmap``` directory, using the
following command.

.. code-block:: bash

    cd starmap
    pipenv shell
    pipenv install # Only needs to be done the first time.
    python starmap/db_create.py --schema=[pipeline-schema]


.. _Google MySQL: https://cloud.google.com/sql/docs/mysql/
.. _Google Whats My Ip: https://www.google.com/search?q=what%27s+my+ip
