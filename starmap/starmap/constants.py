"""Common values shared throughout the codebase."""
import os

# Default values for output data paths.  These are used in the docker-compose files when
# mounting external data directories within a container.
PROCESSED = 'processed'
VIZ = 'viz'

OUTPUT_DIRS = {
    PROCESSED: os.environ.get('STARMAP_PROCESSED_DATA_PATH', '/data/processed'),
    VIZ: os.environ.get('STARMAP_VIZ_DATA_PATH', 'data/viz'),
}
