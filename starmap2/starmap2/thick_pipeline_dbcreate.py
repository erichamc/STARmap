import argparse
from sqlalchemy import create_engine
from sqlalchemy_utils import create_database, database_exists, drop_database
from starmap2 import thick_pipeline


def main(db_url):
    if database_exists(db_url):
        drop_database(db_url)
    create_database(db_url)
    db_engine = create_engine(db_url)
    thick_pipeline.Metadata.create_all(db_engine)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('db_url', help='Database url, e.g. mysql+pymysql://<user>:<pwd>@<host>/<db>')
    args = parser.parse_args()
    main(args.db_url)
