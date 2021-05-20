"""Module to create an manage dask clusers."""
import enum
import hashlib
import logging
import os
import time

import dask_gateway
import datajoint as dj

from starmap import pipeline

logger = logging.getLogger(__name__)


class DaskClusterError(Exception):
    pass


class ClusterState(enum.IntEnum):
    RUN = 0
    PAUSE = 1
    RESTART = 2


def cluster_wait(cluster, min_workers, wait_time_sec=600, sleep_time_sec=10):
    timeout = time.time() + wait_time_sec
    while time.time() < timeout:
        current_workers = len(cluster.scheduler_info["workers"])
        if current_workers >= min_workers:
            break
        time.sleep(sleep_time_sec)
    else:  # while loop terminates after wait_time_sec
        msg = "Cluster not ready: %s of desired %s" % (current_workers, min_workers)
        raise DaskClusterError(msg)


class ClusterManager:
    def __init__(self, models=None, as_worker=False):
        if models is None:
            models = pipeline.get_models()
        self.cluster = models.DaskCluster
        self.cluster_id = models.DaskClusterId
        self.cluster_state = models.DaskClusterState

        auth = None
        if as_worker:
            logger.warning("Attempting to start gateway using worker credentials")
            worker_token = os.environ.get("WORKER_TOKEN")
            auth = dask_gateway.JupyterHubAuth(api_token=worker_token)

        self.gateway = dask_gateway.Gateway(auth=auth)

        # The api_token is associated with a set of clusters.  A cluster created with
        # an api_token can only be accessed using that api_token.  The hash of the
        # token is used in database insert/fetch, as the database is readable to
        # all users.
        api_token = self.gateway.auth.api_token
        hash_object = hashlib.md5(api_token.encode("utf-8"))

        # Using the hash of the token ensures users tokens do not leak to others
        # via inspection of the database table.
        self.api_token_hash = hash_object.hexdigest()

    def query_id(self):
        return self.cluster_id & {"api_token_hash": self.api_token_hash}

    def query_state(self):
        return self.cluster_state & {"api_token_hash": self.api_token_hash}

    def get_desired_state(self, name):
        try:
            return (self.query_state() & {"cluster_name": name}).fetch1("desired_state")
        except dj.DataJointError:
            return None

    def cluster_info_list(self):
        # + is outer join
        return (self.query_id() + self.query_state()).fetch(as_dict=True)

    def get_client(self, name, wait_time_sec=60, sleep_time_sec=10):
        cluster = self.get_cluster(name, wait_time_sec, sleep_time_sec)
        return cluster.get_client()

    def get_cluster(self, name, wait_time_sec=60, sleep_time_sec=10):
        timeout = time.time() + wait_time_sec
        first = True
        while first or (time.time() < timeout):
            first = False
            try:
                cluster_query = self.query_id() & {"cluster_name": name}
                cluster_id = cluster_query.fetch1("cluster_id")
                return self.gateway.connect(cluster_id)
            except (dask_gateway.GatewayClusterError, ValueError):
                time.sleep(sleep_time_sec)
        else:  # while loop terminates after wait_time_sec
            raise DaskClusterError(f"Timeout waiting for cluster {name}")

    def create_cluster(self, name=None, worker_options=None, paused=False):
        if name is None and worker_options is None:
            raise DaskClusterError("Need to specify one of `name` or `worker_options`")
        if name is not None and worker_options is not None:
            raise DaskClusterError("Cannot specify both `name` and `worker_options`")

        if name:
            columns = [
                "worker_cores",
                "reserved_cores",
                "worker_memory",
                "num_gpus",
                "affinity_label",
            ]
            info = (self.cluster & {"cluster_name": name}).fetch1()
            worker_options = {k: info[k] for k in columns if info[k] is not None}

        options = self.gateway.cluster_options()
        for key, value in worker_options.items():
            options[key] = value
        cluster = self.gateway.new_cluster(options, shutdown_on_close=False)

        desired_state = ClusterState.PAUSE if paused else ClusterState.RUN
        try:
            with self.clsuter_id.connection.transaction:
                self.cluster_id.insert1(
                    dict(
                        cluster_name=name,
                        api_token_hash=self.api_token_hash,
                        cluster_id=cluster.name,
                    )
                )
                self.cluster_state.insert1(
                    dict(
                        cluster_name=name,
                        api_token_hash=self.api_token,
                        state=desired_state,
                    )
                )
        except (dj.DataJointError, KeyError):
            cluster.shutdown()
            raise

        client = cluster.get_client()

        def setup_logging(dask_worker):
            import logging

            root_logger = logging.getLogger()
            root_logger.setLevel(logging.INFO)
            stream_handler = root_logger.handlers[0]
            formatter = logging.Formatter(
                "%(asctime)s.%(msecs)03d %(module)s:%(lineno)s %(levelname)s %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            stream_handler.setFormatter(formatter)

        client.register_worker_callbacks(setup=setup_logging)

        logger.info("Successfully created cluster: %s %s", name, cluster.name)
        return cluster

    def scale_cluster(self, name, num_workers=None):
        """num_workers == None means scale to default value."""
        if num_workers is None:
            num_workers = (self.cluster & {"cluster_name": name}).fetch1("max_workers")
            # Convert to int: dj returns numpy type by default, which is not serializable.
            num_workers = int(num_workers)
        cluster = self.get_cluster(name)
        cluster.scale(num_workers)
        logger.info("Successfully scaled cluster %s to %d", name, num_workers)

    def adapt_cluster(self, name, min_workers=None, max_workers=None):
        """xxx_workers == None means adapt with default values."""
        if min_workers is None or max_workers is None:
            db_min, db_max = (self.cluster & {"cluster_name": name}).fetch1(
                "min_workers", "max_workers"
            )
            # Convert to int: dj returns numpy type by default, which is not serializable.
            db_min, db_max = int(db_min), int(db_max)
            if min_workers is None:
                min_workers = db_min
            if max_workers is None:
                max_workers = db_max
        cluster = self.get_cluster(name)
        cluster.adapt(min_workers, max_workers)
        logger.info(
            "Successfully adapted cluster %s to (%d %d)", name, min_workers, max_workers
        )

    def scale_all_clusters(self, num_workers=None):
        for name in self.query_id().fetch("cluster_name"):
            self.scale_cluster(name, num_workers)

    def adapt_all_clusters(self, min_workers=None, max_workers=None):
        for name in self.query_id().fetch("cluster_name"):
            self.adapt_cluster(name, min_workers, max_workers)

    def shutdown_cluster(self, name):
        try:
            cluster = self.get_cluster(name)
            cluster.shutdown()
            logger.info("Successfully shutdown cluster: %s", name)
        except DaskClusterError:
            logger.warning(
                "Did not find cluster when attempting shutdown, assuming gone: %s", name
            )
            pass
        self._delete_from_db(name)

    def _delete_from_db(self, name):
        with self.clsuter_id.connection.transaction:
            (self.query_id() & {"cluster_name": name}).delete_quick()
            (self.query_state() & {"cluster_name": name}).delete_quick()

    def shutdown_all_clusters(self):
        for name in self.query_id().fetch("cluster_name"):
            self.shutdown_cluster(name)

    def check(self):
        db_ids = set(self.query_id().fetch("cluster_id"))
        # NOTE: The following uses self.gateway, which returns cluster objects
        gw_ids = {c.name for c in self.gateway.list_clusters()}
        if db_ids != gw_ids:
            raise DaskClusterError(
                "Database and Gateway differ (use .cull() to sync):\ndatabase: %s\ngateway: %s"
                % (db_ids, gw_ids)
            )

    def cull(self):
        db_clusters = self.query_id().fetch(as_dict=True)
        # NOTE: The following uses self.gateway, which returns cluster objects
        gw_ids = {c.name for c in self.gateway.list_clusters()}

        for db_cluster in db_clusters:
            if db_cluster["cluster_id"] not in gw_ids:
                logger.info(
                    "Removing cluster from db: %s %s",
                    db_cluster["cluster_name"],
                    db_cluster["cluster_id"],
                )
                self._delete_from_db(db_cluster["name"])

        db_ids = self.query_id().fetch("cluster_id")
        for gw_id in gw_ids:
            if gw_id not in db_ids:
                logger.info("Stopping gateway cluster: %s", gw_id)
                self.gateway.stop_cluster(gw_id)

    def manage_loop(self, wait_time_sec=10):
        while True:
            self.manage()
            time.sleep(wait_time_sec)

    def manage(self):
        for cluster_info in self.cluster_info_list():
            cluster_name = cluster_info.get("cluster_name")
            desired_state = cluster_info.get("desired_state")
            cluster_id = cluster_info.get("cluster_id")

            paused = desired_state == ClusterState.PAUSE

            if desired_state is None:
                self.shutdown_cluster(cluster_name)
            elif cluster_id is None:
                self.create_cluster(cluster_name, paused=paused)
                try:
                    self.self.gateway.connect(cluster_id)
                except DaskClusterError as exc:  # Cluster is not running.
                    logger.warning(
                        "Could not connect to cluster, assuming gone:\n%s\n%s\n%s",
                        cluster_name,
                        cluster_id,
                        exc,
                    )
                    self._delete_from_db(cluster_name)
                    self.create_cluster(cluster_name, paused=paused)
                else:  # No exception.  Cluster is running.
                    if desired_state == ClusterState.RESTART:
                        self.shutdown_cluster(cluster_name)
                        self.create_cluster(cluster_name, paused=paused)
