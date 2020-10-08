*******
Testing
*******

Testing uses the pytest_ framework.  Tests are written for low-level methods (unit tests), as well
as for entire pipelines (integration tests).  Much of the code base is covered, but not all.
The goal was to strike a
balance in spending time between being nimble and writing tests. There is good coverage of core
algorithms, and decent end-to-end and integration tests.

Some unit tests have marks (labels) to distinguish extra dependencies or long runtimes:

- `db`: requires external dependency on a mysql db
- `slow`: Test that may take several minutes or longer to complete.
- `bigdata`: requires external depency to large files (i.e., full-size image files).  These
  are kept in GCS and can be retrieved with the following:

    .. code-block:: bash

        gsutil -m rsync -d -r gs://starmap-prod/testdata.big STARmap/starmap/starmap/testdata.big


As an example of using this marks, the faster tests can be run with:

.. code-block:: bash

    pytest starmap -m "not slow"


Tests can be run via containers, which bring up a mysql database container as a dependency.
This can take a while the first time, as the containers need to be built.

.. code-block:: bash

    make test  # Should finish in under 1 minute.  Does fast tests without external depdencies.
    make test_slow  # Could take ~10 minutes.  Does slower tests without external dependencies.


.. _pytest: https://docs.pytest.org
