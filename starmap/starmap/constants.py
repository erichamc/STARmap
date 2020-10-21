"""Common values shared throughout the codebase."""
import logging
import os

logger = logging.getLogger(__name__)

# Default values for output data paths.  These are used in the docker-compose files when
# mounting external data directories within a container.
PROCESSED = 'processed'
VIZ = 'viz'

try:
    OUTPUT_DIRS = {
        PROCESSED: os.environ['STARMAP_PROCESSED_DATA_PATH'],
        VIZ: os.environ['STARMAP_VIZ_DATA_PATH'],
    }
except KeyError:
    logger.error('Output data paths for processed data and viz data not set')
    raise
