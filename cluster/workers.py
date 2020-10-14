"""Script to start works for each starmap Dask cluster."""

import subprocess

cluster_replicas = {
    'io': 1,
    'io_plus': 1,
    'cpu_2_20': 1,
    'cpu_2_180': 1,
    'cpu_8_180': 1,
    'gpu_90': 1,
    'gpu_20': 1,
    'stitch': 10,
}

for cluster, replicas in cluster_replicas.items():
    command = [
        'helm',
        'upgrade',
        '--wait',
        '--install',
        f'starmap-{cluster}',
        'worker/',
        '--values',
        'worker/values.yaml',
        '--set',
        f'cluster={cluster}',
        f'replicaCount={replicas}',
    ]
    subprocess.run(command, check=True)
