"""Script to insert downsampling tasks to queue for the downsample cluster."""
import argparse
import os
import subprocess

from google.cloud import secretmanager_v1
from cloudvolume.lib import Vec
from igneous import task_creation
import taskqueue

parser = argparse.ArgumentParser(description="""
    Submit igneous downsampling tasks to an SQS queue.
    Likely you will need to set GOOGLE_APPLICATION_CREDENTIALS so the GCS bucket can be accessed.
""")

parser.add_argument('--viz_dir',
                    type=str,
                    required=True,
                    help=('Top-level StarMap directory for viz.  The original files should be in'
                          '"viz_dir/viz" and the downsamples will go in "viz_dir/cv".'))
parser.add_argument('--num_mips', type=int, default=4, help='Number of 2x2 downsamples to perform.')
parser.add_argument('--queue', type=str, default='starmap-igneous', help='Name of the SQS queue.')
parser.add_argument('--region_name', type=str, default='us-west-1', help='AWS region of the queue.')
parser.add_argument('--endpoint_url', type=str, help='For using a non-AWS SQS endpoint.  Leave unset for AWS.')
args = parser.parse_args()

src = args.viz_dir + '/viz'
dst = args.viz_dir + '/cv'


# Even though command-line is authenticated and works, the python client does not work.  Use command-line.
# client = secretmanager_v1.SecretManagerServiceClient()
# os.environ['AWS_ACCESS_KEY_ID'] = client.get_secret_version(request={'name': 'aws-access-key-id'})
# os.environ['AWS_SECRET_ACCESS_KEY'] = client.get_secret_version(request={'name': 'aws-secret-access-key'})
def secret2env(secret, env_var):
    result = subprocess.run(['gcloud', 'secrets', 'versions', 'access', '1', '--secret', secret],
                            capture_output=True,
                            check=True)
    os.environ[env_var] = result.stdout.decode('utf-8').strip()


secret2env('aws-access-key-id', 'AWS_ACCESS_KEY_ID')
secret2env('aws-secret-access-key', 'AWS_SECRET_ACCESS_KEY')

with taskqueue.TaskQueue(f'sqs://{args.queue}', region_name=args.region_name, endpoint_url=args.endpoint_url) as tq:
    tasks = task_creation.create_transfer_tasks(src, dst, chunk_size=(128, 128, 16), shape=Vec(2048, 2048, 64))
    tq.insert_all(tasks)
