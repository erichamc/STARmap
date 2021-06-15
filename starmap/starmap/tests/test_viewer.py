import dask
import dask.array as da
import numpy as np
import pytest

from starmap import storage, viewer


@pytest.mark.smoke
def test_viewer_state_image(tmpdir):
    """Verify a neuroglancer viewer state can be created from an image layer."""
    tmpdir = str(tmpdir)
    arr = da.ones((2, 128, 128, 128), dtype=np.uint16, chunks=64)
    tasks = storage.write_cloud_volume(arr, (1, 1, 1), tmpdir, "image")
    dask.compute(tasks)
    state = viewer.viewer_state([("tmp", tmpdir, ["chanA", "chanB"])])

    assert len(state.layers) == 1
    assert hasattr(state.layers[0], "source")
    assert hasattr(state.layers[0], "shader")  # Stats could be read to make shader

    assert len(state.layout) == 1
    assert len(state.layout.children) == 1
    assert len(state.layout.children[0]) == 1
    assert len(state.layout.children[0][0].layers) == 1
    assert state.layout.children[0][0].layers[0] == "tmp"


@pytest.mark.smoke
def test_viewer_state_segmentation(tmpdir):
    """Verify a neuroglancer viewer state can be created from an segmentation layer."""
    tmpdir = str(tmpdir)
    arr = da.ones((1, 128, 128, 128), dtype=np.int32, chunks=64)
    tasks = storage.write_cloud_volume(arr, (1, 1, 1), tmpdir, "segmentation")
    dask.compute(tasks)
    state = viewer.viewer_state([("tmp", tmpdir, "chanA")])

    assert len(state.layers) == 1
    assert hasattr(state.layers[0], "source")
    assert not hasattr(state.layers[0], "shader")  # No shader for segmentation layers

    assert len(state.layout) == 1
    assert len(state.layout.children) == 1
    assert len(state.layout.children[0]) == 1
    assert len(state.layout.children[0][0].layers) == 1
    assert state.layout.children[0][0].layers[0] == "tmp"
