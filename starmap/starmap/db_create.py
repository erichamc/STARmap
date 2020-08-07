"""Short script to create a fresh database.

Requires env vars:
  STARMAP_DB_PREFIX -- e.g., 'prod_20200806'
  STARMAP_PROCESSED_DATA_PATH -- does not need a real value (TODO: do not require this)
"""

import argparse

from starmap import thick_models
from starmap import thin_models

parser = argparse.ArgumentParser(description='Create a database using env vars for connection')
parser.add_argument('--section', type=str, choices=['thick', 'thin'], help='Thin or thick section database')
args = parser.parse_args()

if args.section == 'thick':
    thick_models.get_schema_from_env()
elif args.section == 'thin':
    thin_models.get_schema_from_env()
else:
    raise ValueError('Unknown section type: %s' % args.section)
