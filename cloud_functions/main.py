"""Google Cloud Function for detecting done files for STARMAP data acquisition."""
import logging
import os
import re

# Logging in datajoint.settings outputs the database password to INFO logs!
logging.getLogger('datajoint.settings').setLevel(logging.WARNING)


class DoneFileMonitorError(Exception):
    """Error occurred during Cloud Function monitoring StarMap done files."""


_GCS = None


def gcs():
    global _GCS  # pylint: disable=global-statement
    if not _GCS:
        import gcsfs  # pylint: disable=import-outside-toplevel
        _GCS = gcsfs.GCSFileSystem(cache_timeout=1)  # Limited caching.  Always get fresh results.
    return _GCS


def done_file_monitor(data, context):
    """Main entry point for handling StarMap done files based on GCS file trigger."""
    bucket = data['bucket']
    blob_name = data['name']
    filename = f'gs://{bucket}/{blob_name}'
    print('File notification for "%s"' % filename)

    if not filename.endswith('.done'):
        return

    print('Found done file')
    file_prefix = filename[:-5]

    json_filename = file_prefix + '.json'
    if gcs().exists(json_filename):
        print('Schema done file')
        acquisition_name = get_acquisition_name_from_schema(filename)
        db_kind = get_acquisition_kind(json_filename)
        insert_acquisition(acquisition_name, filename, db_kind)
    else:
        print('Round done file')
        base_prefix = os.path.basename(file_prefix)
        acquisition_name, rnd = get_round_details(filename)
        # Real json_filename needs to be constructed.
        json_filename = get_json_filename_from_round_done_file(acquisition_name, filename)
        db_kind = get_acquisition_kind(json_filename)
        insert_round(acquisition_name, rnd, base_prefix, db_kind)


def get_acquisition_name_from_schema(done_filename):
    """Return aquisition_name from filename pattern.

    Valid format: 20200106OFC8s3_OFC36retro4_config.done
      name = 20200106OFC8s3
    """
    basename = os.path.basename(done_filename)
    match = re.match(r'^(?P<name>[^_]+)_[^_]+_config\.done$', basename)
    if not match:
        raise DoneFileMonitorError('Invalid format for done file: %s' % basename)
    return match.group('name')


def get_json_filename_from_round_done_file(acquisition_name, done_filename):
    json_pattern = os.path.join(os.path.dirname(done_filename), acquisition_name + '*.json')
    globs = gcs().glob(json_pattern)
    if len(globs) != 1:
        raise DoneFileMonitorError('Could not locate schema json file: %s' % json_pattern)
    return globs[0]


def get_acquisition_kind(json_filename):
    import json
    with gcs().open(json_filename, 'r') as json_file:
        config = json.load(json_file)
    if config.get('channel_map', {}).get('combinatorial'):
        return 'thin'
    return 'thick'


def get_secret(client, secret_name):
    project_id = os.environ['GCP_PROJECT']
    resource_name = f'projects/{project_id}/secrets/{secret_name}/versions/latest'
    response = client.access_secret_version(resource_name)
    return response.payload.data.decode('UTF-8')


def get_round_details(done_filename):
    """Return tuple of aquisition_name and round number from filename pattern.

    Valid format: 20200106OFC8s3_round9_2020-05-31_06.11.40.done
      name = 20200106OFC8s3
      round = 9
    """
    basename = os.path.basename(done_filename)
    match = re.match(r'^(?P<name>[^_]+)_round(?P<round>\d+)_\d{4}-\d{2}-\d{2}_\d{2}\.\d{2}\.\d{2}\.done$', basename)
    if not match:
        raise DoneFileMonitorError('Invalid format for done file: %s' % basename)
    return match.groups(['name', 'round'])


def insert_acquisition(name, done_filename, kind):
    models = get_models(kind)
    models.AcquisitionDoneFile.insert1(  # pylint: disable=no-member
        dict(acquisition_name=name, acquisition_done_file=done_filename))


def insert_round(acquisition_name, rnd, prefix, kind):
    models = get_models(kind)
    models.AcquisitionRoundPrefix.insert1(  # pylint: disable=no-member
        dict(acquisition_name=acquisition_name, acquisition_round=rnd, acquisition_round_prefix=prefix))


def get_models(kind):
    from google.cloud import secretmanager
    client = secretmanager.SecretManagerServiceClient()

    starmap_db_prefix = get_secret(client, 'starmap-db-prefix')
    os.environ['DJ_HOST'] = get_secret(client, 'dj-host')
    os.environ['DJ_USER'] = get_secret(client, 'dj-user')
    os.environ['DJ_PASS'] = get_secret(client, 'dj-pass')

    db_name = f'{starmap_db_prefix}_{kind}'

    from datajoint import schemas
    return schemas.VirtualModule('models.py', db_name)
