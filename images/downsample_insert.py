"""Script to insert downsampling tasks to queue for the downsample cluster."""

import argparse
import taskqueue
from igneous import task_creation

parser = argparse.ArgumentParser()
parser.add_argument('--queue_url', type=str, default='https://sqs.us-west-1.amazonaws.com/533153483787/starmap-igneous')
parser.add_argument('--cloudpath', type=str, required=True)
parser.add_argument('--num_mips', type=int, default=4)
args = parser.parse_args()

with taskqueue.TaskQueue(queue_server='sqs', qurl=args.queue_url) as tq:
    tasks = task_creation.create_downsampling_tasks(args.cloudpath, args.num_mips)
    tq.insert_all(tasks)
