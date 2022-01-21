*****
Tools
*****

StarMap leverages open source software created by scientists and software developers.  This page
lists the main technologies behind the StarMap package.

Dask
====

The Dask_ library is created for scalable analysis of large multi-dimensional arrays, integrating
well with numpy, pandas, and scikit-learn. Dask allows analysis of data to seemlessly scale between a single core (small
data), a multi-core machine (medium data), or a cluster of machines (big data).

DataJoint
=========

The DataJoint_ platform defines a pipeline as a collection of steps arranged in a graph defined
by a database schema: database tables are nodes, and foreign keys are directed edges. The deployed workers are
stateless: cluster machines greedily consume outstanding work by asking the database for a chunk of computation to
perform. Intermediate and output data are stored in the database, maintaining a coherent picture of all parameters and
processing steps that occur.

Neuroglancer
============

The Neuroglancer_ project is used to view multi-dimensional data up to Petabytes in scale.

JupyterHub
==========

JupyterHub_ allows groups of StarMap users to access their data and to use the StarMap 
libraries directly.

Flask
=====

Flask_ is a lightweight web app framework.  It was chosen primarily because it is written in python, like
the rest of the project.  It is used for the data portal.

Terraform
=========

Terraform_ is an excellent tool for storing cloud cluster configuration.  It avoids the need to use the web UI
to setup a cluster, and has a nice declarative syntax.  It is used to do basic cluster setup, app deployment,
and turning up/down resources.

.. _Dask: https://dask.org/
.. _DataJoint: https://datajoint.io/
.. _Neuroglancer: https://github.com/google/neuroglancer
.. _JupyterHub: https://zero-to-jupyterhub.readthedocs.io/en/latest/
.. _Flask: https://flask.palletsprojects.com/
.. _Terraform: https://www.terraform.io/
