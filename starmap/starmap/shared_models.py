"""Datajoint schema for general tables used by all pipelines."""
import os

import datajoint as dj

dj.config['enable_python_native_blobs'] = True


def get_models():
    prefix = os.environ['STARMAP_DB_PREFIX']
    _, models = get_schema_and_models_from_args(prefix)
    return models


def get_schema_and_models_from_args(prefix):
    db_name = f'{prefix}_shared'
    schema = dj.schema(db_name)

    class SharedModels:
        @schema
        class DaskClusters(dj.Manual):
            definition = """
            gateway_address: varchar(256)
            name: varchar(32)
            ---
            cluster_id: varchar(64)
            ts = CURRENT_TIMESTAMP : timestamp
            """

    return schema, SharedModels
