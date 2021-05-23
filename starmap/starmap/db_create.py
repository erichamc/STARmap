"""Short script to create a fresh database."""
import argparse
import os
import pprint
import subprocess

import pymysql


def main(use_env, schema):
    if not use_env:
        setup_env(schema)
    create_db()
    create_schema()


def setup_env(schema):
    secret2env("dj-host-public", "DJ_HOST")
    secret2env("dj-user", "DJ_USER")
    secret2env("dj-pass", "DJ_PASS")
    os.environ["STARMAP_DB_PREFIX"] = schema
    print(
        "Setting up databases with schema %(STARMAP_DB_PREFIX)s using %(DJ_USER)s@%(DJ_HOST)s"
        % os.environ
    )


def secret2env(secret, env_var):
    result = subprocess.run(
        ["gcloud", "secrets", "versions", "access", "1", "--secret", secret],
        capture_output=True,
        check=True,
    )
    os.environ[env_var] = result.stdout.decode("utf-8").strip()


def create_db():
    connection = pymysql.connect(
        host=os.environ["DJ_HOST"],
        user=os.environ["DJ_USER"],
        password=os.environ["DJ_PASS"],
    )
    cursor = connection.cursor()
    print("Creating pipeline database")
    schema = os.environ["STARMAP_DB_PREFIX"]
    cursor.execute(f"CREATE DATABASE {schema}_starmap")


def create_schema():
    # The imports have to happen after the DJ_XXX env vars are set.
    from starmap import pipeline

    print("Creating schema")
    models = pipeline.get_models()
    models = [m for m in models.__dict__.keys() if not m.startswith("__")]
    print("DB models:")
    pprint.pprint(models)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--use_env", action="store_true", help="Use env vars to create db."
    )
    parser.add_argument(
        "--schema", help="Name of database schema (only used if --use_env not set)."
    )
    args = parser.parse_args()
    main(args.use_env, args.schema)
