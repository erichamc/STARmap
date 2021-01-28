StarMap Pipeline Input Specification
====================================

This document provides details about the image and metadata files ingested by
the StarMap pipeline.  The metadata files come from two sources:

- *Imaging System*:
  Details about the lasers, optics, filters, point spread functions, and image format.

- *Acquisition System:*
  Configuration of round and channel chemistry and barcodes.

Definitions and Conventions
---------------------------

Common conventions used throughout the metadata files are captured in this section.


Dataset
~~~~~~~

A dataset consists of:

- Imaging system metadata

- Acquisition configuration metadata

- Multiple rounds of data acquisition:

  - Each round consists a grid of overlapping fields imaged in multiple channels

- PSF images for each channel


Coordinate System
~~~~~~~~~~~~~~~~~

The coordinate system is always defined with the same axes pointing in the
same dimensions.  All movements and directions are always defined relative
to this coordinate system.  The origin of the coordinate system is defined by
the imaging hardware, using the following directions:

- z: depth, +z in
- y: height, +y bottom
- x: width, +x right


Filenames
~~~~~~~~~

All filenames are specified using lowercase-alphanumeric characters along with
slash and underscore.  Underscores are used to separate meaningful pieces of a
directory or filename (e.g. between date and time).


Imaging Configuration
---------------------

Image Files
~~~~~~~~~~~

Imaging files are arranged in a hiearchical directory format, with levels
corresponding to dataset, round, and channel.  The directory leaves consist
of one file per field-of-view. Each image is stored as a single TIFF file.
A filename would follow this pattern::

  <dataset>/<roundname>/CH_<channel>/<dataset>_<roundname>_CH_<channel>_F<fov>.tiff

The roundname contains the round number, as well as the date and time of the acquisition::

  round<round>_<date>_<time>

Each element above adheres to the filename conventions above, plus the following:

- dataset: string with max 30 chars

- prefix: string with max 30 chars

- date: 8 digits, YYYYMMDD, padded with zeros

- time: 6 digits, HHMMSS, padded with zeros

- fov: 3 digits, padded with zeros


PSF Files
~~~~~~~~~

In addition to imaging files, the system should create PSF files, which are
stored in a parallel directory structure::

  <dataset>/psf/CH_<channel>/<dataset>_psf_CH_<channel>.tiff


Atomic Files and Directories
----------------------------

Metadata files and per-round imaging should be written atomicly.  Meaning,
as the data is written, it should be in a temporary location and then
atomicly renamed/moved to the final location.

If helpful, the temporary location can be with an agreed upon suffix like
``.tmp<timestamp>``.  Anything containing this suffix will be ignored by
downstream processes.


Imaging Metadata
~~~~~~~~~~~~~~~~

The metadata file is a JSON file with a single dictionary object.  The
format is currently given by way of example, but may be defined in a
schema once it is agreed upon::

  <dataset>/<dataset>.imaging.json

.. literalinclude:: imaging_metadata_example.json
  :language: JSON


Acquisition Configuration
-------------------------

Acquisition Metadata
~~~~~~~~~~~~~~~~~~~~

The acquisition metadata file is a JSON file with a single dictionary object.  The
format is currently given by way of example, but may be defined in a
schema once it is agreed upon::

  <dataset>/<dataset>.acquisition.json


.. literalinclude:: acquisition_metadata_example.json
  :language: JSON


Additional Metadata
-------------------

Additional configuration may be output for the imaging and acquisition systems,
so long as it is consistent with the data output above.
