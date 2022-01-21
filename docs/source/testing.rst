*******
Testing
*******

Testing uses the pytest_ framework.  Tests are written for low-level methods (unit tests), as well
as for entire pipelines (integration tests).  Much of the code base is covered, but not all.
The goal was to strike a
balance in spending time between being nimble and writing tests. There is good coverage of core
algorithms, and decent end-to-end and integration tests.

Some unit tests have marks (labels) to distinguish extra dependencies or long runtimes:

- `smoke`: fast tests of the basic algorithm, plus a few slower, important checks
- `db`: requires external dependency on a mysql db
- `slow`: Test that may take several minutes or longer to complete.
- `bigdata`: requires external depency to large files (i.e., full-size image files).  These
  are kept in DVC_ and can be retrieved with the following:

    .. code-block:: bash

        dvc pull


As an example of using this marks, the basic "smoke" tests can be run with:

.. code-block:: bash

    pytest starmap -m smoke


Tests can be run via containers, which bring up a mysql database container as a dependency.
This can take a while the first time, as the containers need to be built.

.. code-block:: bash

    make test  # Should finish in under 1 minute.  Does fast tests without external depdencies.
    

.. _pytest: https://docs.pytest.org
.. _DVC: https://dvc.org/
