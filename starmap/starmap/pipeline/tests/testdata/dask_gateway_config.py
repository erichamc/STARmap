from dask_gateway_server.options import Float, Integer, Options, Select

c.Backend.cluster_options = Options(  # noqa
    Integer("worker_cores", default=1, label="Worker Cores"),
    Float("reserved_cores", default=1, label="Reserved Cores"),
    Integer("worker_memory", default=1, label="Worker Memory"),
    Integer("num_gpus", default=0, label="Worker GPUs"),
    Select("affinity_label", ["none", "stitcher"], default="none"),
    Integer("skip_decide_worker", default=0, label="Turn off Scheduler decide_worker"),
)
