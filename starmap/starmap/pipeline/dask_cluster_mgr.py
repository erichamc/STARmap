#!/usr/bin/env python3
"""Utilties to create and manage dask clusters."""
import hashlib
import logging
import os
import signal
import socket

import dask_gateway
import datajoint as dj
from tenacity import retry, stop_after_delay, wait_random_exponential

logger = logging.getLogger(__name__)


class DaskClusterError(Exception):
    pass


def create_gateway(as_worker=False):
    auth = None
    if as_worker:
        logger.warning("Starting gateway using worker credentials")
        worker_token = os.environ.get("WORKER_TOKEN")
        auth = dask_gateway.JupyterHubAuth(api_token=worker_token)
    return dask_gateway.Gateway(auth=auth)


class DaskClusterManager:
    def __init__(self, kind, models, gateway=None, hostname=None):
        signal.signal(signal.SIGINT, self.shutdown_gracefully)
        signal.signal(signal.SIGTERM, self.shutdown_gracefully)

        self.kind = kind
        self._models = models
        if hostname is None:
            hostname = socket.gethostname()

        try:
            cluster_defn = (
                self._models.DaskCluster & {"cluster_kind": self.kind}
            ).fetch1()
        except dj.DataJointError as err:
            raise DaskClusterError("Worker kind not known: %s" % self.kind) from err
        logger.info("Cluster definition: %s", cluster_defn)

        # The api_token is associated with a set of clusters.  A cluster created with
        # an api_token can only be accessed using that api_token.  The hash of the
        # token is used in database insert/fetch, as the database is readable to
        # all users.
        if gateway and hasattr(gateway.auth, "api_token"):
            api_token = gateway.auth.api_token
            hash_object = hashlib.md5(api_token.encode("utf-8"))

            # Using the hash of the token ensures users tokens do not leak to others
            # via inspection of the database table.
            api_token_hash = hash_object.hexdigest()
        else:  # In non-auth settings, each manager gets unique random id.
            import random

            api_token_hash = "%030x" % random.randrange(16 ** 32)

        if kind == "local":
            self.cluster = None
            self.client = None
            cluster_name = ""
        else:
            if gateway is None:
                raise DaskClusterError("Must provide gateway for non-local cluster")
            cluster_options = gateway.cluster_options()
            option_keys = [
                "worker_cores",
                "reserved_cores",
                "worker_memory",
                "num_gpus",
                "affinity_label",
                "skip_decide_worker",
            ]
            for key in option_keys:
                if cluster_defn[key] is not None:
                    cluster_options[key] = cluster_defn[key]

            self.cluster = gateway.new_cluster(cluster_options)
            self.client = self.cluster.get_client()
            cluster_name = self.cluster.name

            def setup_logging(dask_worker):
                """Setup worker logging handlers and formatters."""
                import logging

                root_logger = logging.getLogger()
                root_logger.setLevel(logging.INFO)
                # By default, only one handler and its the stream handler
                stream_handler = root_logger.handlers[0]
                formatter = logging.Formatter(
                    "%(asctime)s.%(msecs)03d %(module)s:%(lineno)s %(levelname)s %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                )
                stream_handler.setFormatter(formatter)

            self.client.register_worker_callbacks(setup=setup_logging)

        self._cluster_details = dict(
            api_token_hash=api_token_hash,
            hostname=hostname,
            cluster_kind=kind,
            cluster_name=cluster_name,
        )
        self._models.DaskClusterDetails.insert1(self._cluster_details)
        logger.info("Successfully created cluster: %s %s", kind, cluster_name)

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception_value, traceback):
        self.shutdown_gracefully()

    def shutdown_gracefully(self, signum=None, frame=None):
        logger.info("Shutting down with signal %s", signum)
        (self._models.DaskClusterDetails & self._cluster_details).delete_quick()
        if self.cluster:
            self.cluster.shutdown()
        self.cluster = None
        self.client = None

    def scale(self):
        query = self._models.DaskCluster & {"cluster_kind": self.kind}
        num_workers = query.fetch1("num_workers")
        self.scale_by_num(num_workers)

    def scale_by_num(self, num_workers, min_workers=None):
        if not self.cluster:
            return
        num_workers = int(num_workers)  # convert np.int returned by datajoint
        if min_workers is None:
            min_workers = max(1, num_workers // 2)
        assert min_workers <= num_workers
        self.cluster.scale(num_workers)
        self.cluster_check(min_workers)

    def scale_by_table(self, table_name, stitch_algorithm=None, frac=0.5):
        restrict = {
            "cluster_kind": self.kind,
            "table_name": table_name,
            "stitch_algorith": stitch_algorithm,
        }
        query = self._models.DaskClusterTableJoin & restrict
        # This should be unique, though not enforced by schema.
        num_workers = query.fetch1("num_workers")
        self.scale_by_num(num_workers)

    @retry(
        stop=stop_after_delay(1200),
        wait=wait_random_exponential(multiplier=1, min=10, max=60),
    )
    def cluster_check(self, min_workers):
        if not self.cluster:
            return
        current_workers = len(self.cluster.scheduler_info["workers"])
        if current_workers < min_workers:
            msg = "Cluster not ready: %s of desired %s" % (current_workers, min_workers)
            raise DaskClusterError(msg)
