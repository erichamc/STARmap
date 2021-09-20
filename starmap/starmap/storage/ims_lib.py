import dask
import h5py

from starmap import storage
from starmap.storage import terastitcher_xml
from starmap.utils import io_lib, os_lib


def ims_to_tiff_stack(round_prefix, num_channels, shape, fov_len, path, fovs=None):
    """Convert a round of IMS files to a TIFF stack.

    Returns
    -------
    tasks: list of dask tasks
        Each task writes all the channels from one FOV.
    """
    tasks = []
    layout = storage.extract_layout(round_prefix)
    mapping = {}
    for z_slice in layout:
        for y_slice in z_slice:
            for fov in y_slice:
                fov_str = str(fov).zfill(fov_len)
                basename = f"F{fov_str}.tif"
                mapping[fov] = basename
                if fovs is not None and fov not in fovs:
                    continue
                if fov_len > 0:
                    hdf5_fname = round_prefix + f"_F{fov_str}.ims"
                else:
                    hdf5_fname = round_prefix + ".ims"

                task = dask.delayed(convert_hdf5)(
                    hdf5_fname, num_channels, shape, path, basename
                )
                tasks.append(task)

    xml_ims = os_lib.fopen(round_prefix + ".xml", "r").read()
    for channel in range(num_channels):
        # Update the original IMS XML from the scope to point to single-channel
        # TIFF stacks, with the orientation flipped (due to some mismatch between
        # the microscope and terastitcher XML formats).
        xml_channel = terastitcher_xml.flip(xml_ims)
        xml_channel = terastitcher_xml.update_dir(
            xml_channel, os_lib.join(path, f"CH_{channel}")
        )
        xml_channel = terastitcher_xml.update_num_channels(xml_channel, 1)
        xml_tiff = terastitcher_xml.update_fields(
            xml_channel, mapping, mapvalue_is_filename=True
        )
        xml_fname = os_lib.join(path, f"CH_{channel}", f"CH_{channel}.xml")
        os_lib.makedirs(os_lib.dirname(xml_fname), exist_ok=True)
        os_lib.fopen(xml_fname, "w").write(xml_tiff)

    return tasks


def convert_hdf5(h5_path, num_channels, shape, tiff_path, basename):
    if os_lib.is_local(h5_path):
        import contextlib

        ctx = contextlib.nullcontext()
    else:
        import tempfile

        ctx = tempfile.TemporaryDirectory(dir="/workdir")

    with ctx as tmpdir:
        if os_lib.is_local(h5_path):
            local_h5_path = h5_path
        else:
            local_h5_path = os_lib.join(tmpdir, "h5", "local.h5")
            os_lib.copy(h5_path, local_h5_path)

        for channel in range(num_channels):
            group = f"DataSet/ResolutionLevel 0/TimePoint 0/Channel {channel}/Data"
            with h5py.File(local_h5_path, "r") as h5file:
                arr = h5file[group]
                arr = arr[: shape[0], : shape[1], : shape[2]]

            if os_lib.is_local(tiff_path):
                local_tiff_dir = os_lib.join(tiff_path, f"CH_{channel}")
            else:
                local_tiff_dir = os_lib.join(tmpdir, "tiff", f"CH_{channel}")
            os_lib.makedirs(local_tiff_dir, exist_ok=True)

            local_tiff_path = os_lib.join(local_tiff_dir, basename)
            io_lib.write_tiff(local_tiff_path, arr)

        if not os_lib.is_local(tiff_path):
            # TODO: Recursive copy in GCS works slightly differently -- directory does
            # not have to exist.
            os_lib.gcs().put(os_lib.join(tmpdir, "tiff"), tiff_path, recursive=True)
