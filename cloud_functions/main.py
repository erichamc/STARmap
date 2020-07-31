"""Google Cloud Function for detecting done files for STARMAP data acquisition."""
import logging
import pprint

# Logging in datajoint.settings outputs the database password to INFO logs!
logging.getLogger('datajoint.settings').setLevel(logging.WARNING)


def done_file_monitor(data, context):
    bucket = data['bucket']
    name = data['name']
    filename = f'gs://{bucket}/{name}'
    print('File notification for %s' % filename)

    if filename.endswith('.done'):
        print('Found done file')
        json_filename = filename[:-4] + 'json'
        import gcsfs
        gcs_fs = gcsfs.GCSFileSystem(cache_timeout=1)
        if gcs_fs.exists(json_filename):  # Initial config file ready.
            print('Found json file')
            import json
            with gcs_fs.open(json_filename, 'r') as json_file:
                config = json.load(json_file)
            if config.get('channel_map', {}).get('combinatorial'):
                insert_acquisition(filename, 'thin')
            else:
                insert_acquisition(filename, 'thick')
        # else:  # TODO: Write code for a round done file


def insert_acquisition(done_file, kind):
    import os

    dirname = os.path.dirname(done_file)
    name = os.path.basename(dirname)

    from google.cloud import secretmanager
    client = secretmanager.SecretManagerServiceClient()

    starmap_db_prefix = get_secret(client, 'starmap-db-prefix')
    os.environ['DJ_HOST'] = get_secret(client, 'dj-host')
    os.environ['DJ_USER'] = get_secret(client, 'dj-user')
    os.environ['DJ_PASS'] = get_secret(client, 'dj-pass')

    db_name = f'{starmap_db_prefix}_{kind}'

    from datajoint import schemas
    print('Inserting file into %s: %s' % (db_name, done_file))
    models = schemas.VirtualModule('models.py', db_name)
    models.AcquisitionDoneFile.insert1(  # pylint: disable=no-member
        dict(acquisition_name=name, acquisition_done_file=done_file))


def get_secret(client, secret_name):
    import os
    project_id = os.environ['GCP_PROJECT']
    resource_name = f'projects/{project_id}/secrets/{secret_name}/versions/latest'
    response = client.access_secret_version(resource_name)
    return response.payload.data.decode('UTF-8')
