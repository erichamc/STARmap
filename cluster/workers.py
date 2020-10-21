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
    print(f'Setting up {cluster} with {replicas} replica')
    cluster_name = cluster.replace('_', '-')
    command = [
        'helm',
        'upgrade',
        '--wait',
        '--install',
        f'starmap-{cluster}'.replace('_', '-'),
        'worker/',
        '--values',
        'worker/values.yaml',
        '--set',
        f'cluster={cluster}',
        '--set',
        f'cluster_name={cluster_name}',
        '--set',
        f'replicaCount={replicas}',
    ]
    subprocess.run(command, check=True)
