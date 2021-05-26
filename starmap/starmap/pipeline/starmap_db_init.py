"""Short script to create a fresh database with necessary metadata."""
import argparse
import os
import pprint

import pymysql

from starmap import pipeline
from starmap.pipeline import dask_clusters


def init(processing_dir, visualization_dir, location):
    connection = pymysql.connect(
        host=os.environ["DJ_HOST"],
        user=os.environ["DJ_USER"],
        password=os.environ["DJ_PASS"],
    )
    cursor = connection.cursor()
    schema = os.environ["STARMAP_DB_PREFIX"]
    schema_full = f"{schema}_starmap"
    print(f"Creating pipeline db: {schema_full}")
    cursor.execute(f"CREATE DATABASE {schema_full}")

    print("Creating schema")
    schema, models = pipeline.get_schema_and_models()
    models_list = [m for m in models.__dict__.keys() if not m.startswith("__")]
    print("DB models:")
    pprint.pprint(models_list)

    models.Constants.insert(
        [
            {"name": "processing_dir", "value": processing_dir},
            {"name": "visualization_dir", "value": visualization_dir},
        ]
    )

    if location == "cloud":
        print("Setting up dask cluster metadata for cloud-based processing")
        dask_clusters.setup_for_cloud(models)
    elif location == "local":
        print("Setting up dask cluster metadata for local processing")
        dask_clusters.setup_for_local(schema, models)

    return schema, models


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--processing_dir",
        required=True,
        help="Top-level dir for data processing output",
    )
    parser.add_argument(
        "--visualization_dir",
        required=True,
        help="Top-level dir for data visualization output",
    )
    parser.add_argument(
        "--location",
        choices=["local", "cloud", "custom"],
        required=True,
        help="Default dask cloud cluster setup",
    )
    args = parser.parse_args()
    init(args.processing_dir, args.visualization_dir, args.location)
