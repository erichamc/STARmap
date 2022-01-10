"""Google Cloud Function for detecting done files for STARMAP data acquisition."""
import logging
import os
import re

# Logging in datajoint.settings outputs the database password to INFO logs!
logging.getLogger("datajoint.settings").setLevel(logging.WARNING)


class DoneFileMonitorError(Exception):
    """Error occurred during Cloud Function monitoring StarMap done files."""


def gcs():
    import gcsfs

    return gcsfs.GCSFileSystem()


def done_file_by_http(request):
    """Main entry point for handling StarMap done files based on http trigger."""
    filename = request.args["filename"]
    print('HTTP notification for "%s"' % filename)
    if not filename.endswith(".done"):
        return
    done_file_monitor(filename)
    return "OK"


def done_file_by_trigger(data, context):
    """Main entry point for handling StarMap done files based on GCS file trigger."""
    bucket = data["bucket"]
    blob_name = data["name"]
    filename = f"gs://{bucket}/{blob_name}"
    if not filename.endswith(".done"):
        return
    print('GCS Trigger notification for "%s"' % filename)
    done_file_monitor(filename)


def done_file_monitor(filename):
    assert filename[-5:] == ".done"

    json_filename = filename[:-5] + ".json"
    if gcs().exists(json_filename):
        print("Schema done file")
        acquisition_name = get_acquisition_name(filename)
        insert_acquisition(acquisition_name, filename)
    else:
        print("Round done file")
        acquisition_name, rnd, prefix = get_round_details(filename)
        insert_round(acquisition_name, rnd, prefix)


def get_acquisition_name(done_filename):
    """Return aquisition_name from filename pattern.

    Valid format: 20200106OFC8s3_OFC36retro4_config.done
      name = "20200106OFC8s3"
    """
    basename = os.path.basename(done_filename)
    match = re.match(r"^(?P<name>[^_]+).*_config\.done$", basename)
    if not match:
        raise DoneFileMonitorError("Invalid format for done file: %s" % basename)
    return match.group("name")


def get_round_details(done_filename):
    """Return tuple of aquisition_name and round number from filename pattern.

    Valid format (old): 20200106OFC8s3_round9_2020-05-31_06.11.40.done
    Valid format (new): 20200106OFC8s3/experimental/round9_2020-05-31_06.11.40.done
      name = "20200106OFC8s3"
      round = 9
      prefix = "20200106OFC8s3_round9_2020-05-31_06.11.40"
    """
    basename = os.path.basename(done_filename)
    match_old = re.match(
        r"^(?P<name>.+)_round(?P<round>\d+)_\d{4}-\d{2}-\d{2}_\d{2}\.\d{2}\.\d{2}\.done$",
        basename,
    )
    if match_old:
        dct = match_old.groupdict()
        return dct["name"], int(dct["round"]), basename[:-5]

    match_new = re.match(
        r".*/(?P<name>[^/]+)/experimental/(?P<prefix>round(?P<round>\d+)_\d{8}_\d{6})\.done$",
        done_filename,
    )

    if match_new:
        dct = match_new.groupdict()
        return dct["name"], int(dct["round"]), dct["prefix"]

    raise DoneFileMonitorError("Invalid format for done file: %s" % done_filename)


def insert_acquisition(name, done_filename):
    models = get_models()
    models.AcquisitionDoneFile.insert1(
        dict(acquisition_name=name, acquisition_done_file=done_filename)
    )


def insert_round(acquisition_name, rnd, prefix):
    models = get_models()
    models.AcquisitionRoundPrefix.insert1(
        dict(
            acquisition_name=acquisition_name,
            acquisition_round=rnd,
            acquisition_round_prefix=prefix,
        )
    )


def get_models():
    from datajoint import schemas

    db_name = os.environ["STARMAP_DB"]
    return schemas.VirtualModule("models.py", db_name)
