"""Short script to create a fresh database."""
import argparse
import os
import subprocess

import pymysql


def main(schema):
    setup_env(schema)
    create_db(schema)
    create_schema()


def setup_env(schema):
    secret2env('dj-host-public', 'DJ_HOST')
    secret2env('dj-user', 'DJ_USER')
    secret2env('dj-pass', 'DJ_PASS')
    os.environ['STARMAP_DB_PREFIX'] = schema
    print('Setting up databases with schema %(STARMAP_DB_PREFIX)s using %(DJ_USER)s@%(DJ_HOST)s' % os.environ)


def secret2env(secret, env_var):
    result = subprocess.run(['gcloud', 'secrets', 'versions', 'access', '1', '--secret', secret],
                            capture_output=True,
                            check=True)
    os.environ[env_var] = result.stdout.decode('utf-8').strip()


def create_db(schema):
    connection = pymysql.connect(host=os.environ['DJ_HOST'], user=os.environ['DJ_USER'], password=os.environ['DJ_PASS'])
    cursor = connection.cursor()
    print('Creating thin section database')
    cursor.execute(f'CREATE DATABASE {schema}_thin')
    print('Creating thick section database')
    cursor.execute(f'CREATE DATABASE {schema}_thick')


def create_schema():
    # pylint: disable=import-outside-toplevel
    # The imports have to happen after the DJ_XXX env vars are set.
    from starmap import thick_models
    from starmap import thin_models
    print('Creating thick section schema')
    thick_models.get_models()
    print('Creating thin section schema')
    thin_models.get_models()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--schema', required=True, help='Name of database schema.')
    args = parser.parse_args()
    main(args.schema)
