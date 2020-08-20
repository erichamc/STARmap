"""Short script to create a fresh database."""

import argparse
import os

from starmap import thick_models
from starmap import thin_models

parser = argparse.ArgumentParser(description='Create a database using env vars for connection')
parser.add_argument('--schema', type=str, help='Datajoint schema (prefix)')
parser.add_argument('--section', type=str, choices=['thick', 'thin'], help='Thin or thick section database')
args = parser.parse_args()

print('Setting up database using %(DJ_USER)s@%(DJ_HOST)s' % os.environ)
input('Press Enter to continue or Control-C to stop.')

if args.section == 'thick':
    thick_models.get_schema(args.schema, '')
elif args.section == 'thin':
    thin_models.get_schema(args.schema, '')
else:
    raise ValueError('Unknown section type: %s' % args.section)
