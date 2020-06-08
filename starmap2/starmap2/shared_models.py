"""Datajoint schema for general tables used by all pipelines."""
import os

import datajoint as dj

dj.config['enable_python_native_blobs'] = True


def get_schema_from_env():
    prefix = os.environ['STARMAP_DB_PREFIX']
    return get_schema(prefix)


def get_schema(prefix):
    db_name = f'{prefix}_shared'
    schema = dj.schema(db_name)

    class SharedModels:
        @schema
        class DaskClusters(dj.Manual):
            definition = """
            name: varchar(32)
            gateway_address: varchar(256)
            ---
            cluster_id: varchar(64)
            ts = CURRENT_TIMESTAMP : timestamp
            """

    return schema, SharedModels
