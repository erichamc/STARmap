"""Utility for creating a taskqueue client for an AWS SQS queue."""
import logging
import os

import taskqueue

logger = logging.getLogger(__name__)


def create():
    """Create a taskqueue.TaskQueue object an AWS SQS queue.

    The following environmental variable must be set:
      SQS_QUEUE: AWS SWS Queue that hold downsampling work

    If SQS queue is on AWS, the following environmental variables must be set:
      AWS_REGION_NAME: The AWS region where the queue resides.
      AWS_ACCESS_KEY_ID: AWS authentication key
      AWS_SECRET_ACCESS_KEY: AWS authentication secret

    If the SQS queue is custom, the following environmental variable must be set:
      SQS_ENDPOINT_URL: The endpoint of the SQS service (not the QUEUE endpoint!)
    """
    if "SQS_QUEUE" not in os.environ:
        return None

    queue = os.environ["SQS_QUEUE"]
    logger.info("Adding downsample task to %s", queue)
    region_name = os.environ.get("SQS_REGION_NAME")  # AWS SQS
    endpoint_url = os.environ.get("SQS_ENDPOINT_URL")  # Custom SQS
    if endpoint_url:
        if region_name:
            raise ValueError(
                "Should not set SQS_REGION_NAME if SQS_ENDPOINT_URL is set."
            )
        region_name = "us-east-1"  # Set a default underneath the hood, though one is not supposed to be set.
    return taskqueue.TaskQueue(
        f"sqs://{queue}", region_name=region_name, endpoint_url=endpoint_url
    )
