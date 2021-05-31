#!/usr/bin/env python3
import logging

from starmap.pipeline import dask_cluster_mgr


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mgr = dask_cluster_mgr.ClusterManager.create(shutdown_on_close=False)
    mgr.manage_loop()
