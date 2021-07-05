#!/usr/bin/env python3
"""Utilties to create and manage dask clusters."""
import hashlib
import logging
import os
import random
import re
import requests
import signal
import socket
import time

import dask_gateway
from prometheus_client import parser
from tenacity import retry, stop_after_delay, wait_random_exponential

logger = logging.getLogger(__name__)

MAX_SCHEDULER_MEMORY = 800 * 1024 * 1024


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
    def __init__(
        self,
        kind,
        cluster_defn,
        table_join,
        cluster_details_model,
        gateway=None,
        api_token=None,
    ):
        signal.signal(signal.SIGINT, self.shutdown_gracefully)
        signal.signal(signal.SIGTERM, self.shutdown_gracefully)

        self.kind = kind
        self._cluster_defn = cluster_defn
        self.table_join = table_join
        self._cluster_details_model = cluster_details_model
        hostname = socket.gethostname()

        logger.info("Cluster definition for %s: %s", kind, cluster_defn)

        # The api_token is associated with a set of clusters.  A cluster created with
        # an api_token can only be accessed using that api_token.  The hash of the
        # token is used in database insert/fetch, as the database is readable to
        # all users.
        if gateway and hasattr(gateway.auth, "api_token"):
            if api_token is not None:
                raise ValueError("Cannot provide api_token and authenticated gateway")
            api_token = gateway.auth.api_token
        else:
            if api_token is None:
                raise ValueError("Must provide api_token if not using authentication")
        # Using the hash of the token ensures users tokens do not leak to others
        # via inspection of the database table.
        hasher = hashlib.md5(api_token.encode())
        api_token_hash = hasher.hexdigest()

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
                "node_pool",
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

        restrict = dict(api_token_hash=api_token_hash, hostname=hostname)
        old_cluster_query = self._cluster_details_model & restrict
        if len(old_cluster_query):
            old_cluster_details = old_cluster_query.fetch1()
            logger.error("Existing cluster being removed: %s", old_cluster_details)
            gateway.stop_cluster(old_cluster_details["cluster_name"])
            old_cluster_query.delete_quick()
        self._cluster_details_model.insert1(self._cluster_details)
        logger.info("Successfully created cluster: %s", self._cluster_details)

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception_value, traceback):
        self.shutdown_gracefully()

    def shutdown_gracefully(self, signum=None, frame=None):
        logger.info("Shutting down with signal %s", signum)
        if self.cluster:
            # Add some randomization to avoid overwhelming the gateway
            # in case many clusters are shutting down simultaneously.
            time.sleep(random.uniform(0, 5))
            logger.info("Stopping cluster")
            self.cluster.shutdown()
            self.cluster = None
            self.client = None
        logger.info("Cleaning up database")
        (self._cluster_details_model & self._cluster_details).delete_quick()

    def health_check(self):
        if self.cluster is None:
            return

        # Lookup prometheus metrics of scheduler.
        scheduler_address = self.cluster.scheduler_info["address"]
        match = re.match("^tls://(.*):8786$", scheduler_address)
        ip_addr = match.group(1)
        url = f"http://{ip_addr}:8787/metrics"
        response = requests.get(url)

        # If memory has grown too large, cleanup and exit.
        resident_memory = "process_resident_memory_bytes"  # family and sample name
        for family in parser.text_string_to_metric_families(response.text):
            if family.name == resident_memory:
                for sample in family.samples:
                    if sample.name == resident_memory:
                        if sample.value > MAX_SCHEDULER_MEMORY:
                            self.shutdown_gracefully()
                            raise SystemExit("Memory reached: %s" % sample.value)
                        return

    def scale_or_adapt(self):
        if self._cluster_defn["adapt"]:
            self.adapt()
        else:
            self.scale()

    def scale(self):
        num_workers = self._cluster_defn["num_workers"]
        self._scale(num_workers)

    def adapt(self):
        min_workers = self._cluster_defn["min_workers"]
        num_workers = self._cluster_defn["num_workers"]
        self._adapt(min_workers, num_workers)

    def _adapt(self, min_workers, max_workers):
        if not self.cluster:
            return
        logger.info("Adapting cluster in range %d - %d", min_workers, max_workers)
        self.cluster.adapt(min_workers, max_workers)
        self.cluster_check(min_workers)

    def _scale(self, num_workers):
        if not self.cluster:
            return
        logger.info("Scaling cluster to %d", num_workers)
        self.cluster.scale(num_workers)
        min_workers = max(1, num_workers // 2)
        self.cluster_check(min_workers)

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
