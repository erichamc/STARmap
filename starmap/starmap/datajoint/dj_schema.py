"""Module to capture all common datajoint setup for our pipelines."""

import os

import datajoint as dj

# Allow advanced blob serialization in database to handle native python objects
# like dictionaries and lists of strings.
# NOTE: Data serialized this way cannot be shared with clients using Matlab API.
#       Store data necessary for Matlab as numpy objects instead.
dj.config['enable_python_native_blobs'] = True


def get(db_basename, context):
    """Create a schema, using a prefix from the env, e.g. ('dev', 'prod', 'test')"""
    prefix = os.environ['DJ_DB_PREFIX']
    db_name = f'{prefix}_{db_basename}'
    return dj.schema(db_name, context)
