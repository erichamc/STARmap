"""Configuration of the different types of dask clusters to be managed."""

import enum


# NOTE: These keys must match the cluster names in cluster/worker/values.yaml
class Cluster(str, enum.Enum):
    """Enums naming the different kinds of dask clusters managed."""
    LOCAL = 'local'  # No cluster, just runs using local threads.
    CPU_2_20 = 'cpu-2-20'
    CPU_8_180 = 'cpu-8-180'
    GPU_20 = 'gpu-20'
    GPU_90 = 'gpu-90'
    IO = 'io'
    STITCH = 'stitch'
    GPU_10 = 'gpu-10'
    GPU_40 = 'gpu-40'
    MXNET_40 = 'mxnet-40'


# Resource specifications for each remote dask cluster.
CLUSTER_RESOURCES = {
    Cluster.CPU_2_20: dict(worker_cores=2, reserved_cores=2, worker_memory=20),
    Cluster.CPU_8_180: dict(worker_cores=8, reserved_cores=8, worker_memory=180),
    Cluster.GPU_10: dict(worker_cores=1, reserved_cores=1, worker_memory=10, num_gpus=1),
    Cluster.GPU_20: dict(worker_cores=1, reserved_cores=1, worker_memory=20, num_gpus=1),
    Cluster.GPU_40: dict(worker_cores=1, reserved_cores=1, worker_memory=40, num_gpus=1),
    Cluster.GPU_90: dict(worker_cores=1, reserved_cores=1, worker_memory=90, num_gpus=1),
    Cluster.MXNET_40: dict(worker_cores=1, reserved_cores=1, worker_memory=40, num_gpus=1),
    Cluster.IO: dict(worker_cores=1, reserved_cores=3.2, worker_memory=20, affinity_label='io'),
    Cluster.STITCH: dict(worker_cores=1, reserved_cores=15, worker_memory=90, num_gpus=1, affinity_label='stitcher'),
}

# Maximum number of workers to allow for each worker type.
CLUSTER_RANGE = {
    Cluster.CPU_2_20: (10, 80),
    Cluster.CPU_8_180: (3, 15),
    Cluster.GPU_10: (20, 100),
    Cluster.GPU_20: (20, 100),
    Cluster.GPU_40: (20, 100),
    Cluster.MXNET_40: (20, 100),
    Cluster.GPU_90: (0, 100),
    Cluster.IO: (20, 100),
    Cluster.STITCH: (0, 20),
}
