"""Short script to create a fresh database."""

import os

from starmap import thick_models
from starmap import thin_models

print('Setting up databases with prefix %(STARMAP_DB_PREFIX)s using %(DJ_USER)s@%(DJ_HOST)s' % os.environ)

thick_models.get_models()
thin_models.get_models()
