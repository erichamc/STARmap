"""Module for customizing logging for running on the cloud and interfacing with StackDriver.

Derived from:
https://medium.com/retailmenot-engineering/formatting-python-logs-for-stackdriver-5a5ddd80761c
"""

import logging
import sys

from pythonjsonlogger import jsonlogger


class _MaxLevelFilter:  # pylint: disable=too-few-public-methods
    """Filter logs below a certain level."""
    def __init__(self, highest_log_level):
        self._highest_log_level = highest_log_level
    def filter(self, log_record):
        """Check if record below our highest level."""
        return log_record.levelno <= self._highest_log_level

def setup_streams():
    """Setup logging to use stdout/stderr streams for writing logs."""
    # A handler for low level logs that should be sent to STDOUT
    info_handler = logging.StreamHandler(sys.stdout)
    info_handler.setLevel(logging.INFO)
    info_handler.addFilter(_MaxLevelFilter(logging.WARNING))
    # A handler for high level logs that should be sent to STDERR
    error_handler = logging.StreamHandler(sys.stderr)
    error_handler.setLevel(logging.ERROR)
    root_logger = logging.getLogger()
    # root logger default level is WARNING, so we'll override to be DEBUG
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(info_handler)
    root_logger.addHandler(error_handler)

def setup_json():
    """Setup logging to use json formatter, which interaces nicely with StackDriver."""
    handler = logging.StreamHandler(sys.stdout)
    formatter = jsonlogger.JsonFormatter()
    handler.setFormatter(formatter)
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)


LOG_FORMAT = ('STARMAP %(asctime)s.%(msecs)03d %(levelname)-7s '
              '%(module)-20s %(lineno)-4d %(message)s')

class StackdriverJsonFormatter(jsonlogger.JsonFormatter):
    """Formats logs that they show up naturally in StackDriver."""

    def __init__(self, *args, **kwargs):
        super().__init__(fmt=LOG_FORMAT, datefmt='%Y-%m-%d %H:%M:%S', style='%', *args, **kwargs)

    def process_log_records(self, log_record):
        """Move `levelname` attribute to `severity`, for better StackDriver display."""
        log_record['severity'] = log_record['levelname']
        del log_record['levelname']
        return log_record