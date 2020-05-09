# Terastitch testdata

The IMS files for the tests are stored in the cloud at: gs://starmap-prod/testdata/starmap/stitch_test

The files are from real data, but have some channels and z-planes removed.  Ideally they would have
some x and y regions removed to make them even smaller, but I could not reliably do that and get
the metadata appropriately updated so that terastitcher would still read them.
