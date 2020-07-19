import os

from google.cloud import secretmanager


def detect_done_file(data, context):
    bucket = data['bucket']
    filename = data['name']

    if filename.endswith('.done'):
        json_file = filename[:-4] + 'json'
        if exists(json_file):
            insert_acquisition(filename)


def insert_acquisition(done_file):
    dirname = os.path.dirname(done_file)
    name = os.path.basename(dirname)

    client = secretmanager.SecretManagerServiceClient()

    starmap_db_prefix = get_secret(client, 'starmap-db-prefix')
    os.environ['DJ_HOST'] = get_secret(client, 'dj-host')
    os.environ['DJ_USER'] = get_secret(client, 'dj-user')
    os.environ['DJ_PASS'] = get_secret(client, 'dj-pass')

    import datajoint as dj
    models = dj.create_virtual_module('thick_models.py', f'{starmap-db-prefix}_thick')
    models.AcquisitionDoneFile.insert1(dict(acquisition_name=name, acquisition_done_file=done_file))


def get_secret(client, secret_name):
    project_id = os.environ['GCP_PROJECT']
    resource_name = f'projects/{project_id}/secrets/{secret_name}/versions/latest'
    response = client.access_secret_version(resource_name)
    return response.payload.data.decode('UTF-8')
