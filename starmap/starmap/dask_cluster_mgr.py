"""Module to create an manage dask clusers."""
import hashlib
import logging
import os
import time

import dask_gateway
import datajoint as dj

from starmap import dask_clusters
from starmap import pipeline

logger = logging.getLogger(__name__)


class DaskClusterError(Exception):
    pass


def create_cluster(kind=None, worker_options=None):
    if kind is None and worker_options is None:
        raise DaskClusterError('Need to specify one of `kind` or `worker_options`')
    if kind is not None and worker_options is not None:
        raise DaskClusterError('Cannot specify both `kind` and `worker_options`')

    if kind:
        if kind not in dask_clusters.CLUSTER_RESOURCES:
            raise DaskClusterError('Unknown dask cluster kind %s.  Should be one of %s' %
                                   (kind, list(dask_clusters.CLUSTER_RESOURCES.keys())))
        worker_options = dask_clusters.CLUSTER_RESOURCES[kind]

    gateway = dask_gateway.Gateway()
    options = gateway.cluster_options()

    for key, value in worker_options.items():
        options[key] = value

    return gateway.new_cluster(options, shutdown_on_close=False)


def cluster_wait(cluster, min_workers, wait_time_sec=600, iter_time_sec=10):
    num_iters = wait_time_sec // iter_time_sec
    while num_iters > 0:
        current_workers = len(cluster.scheduler_info['workers'])
        if current_workers >= min_workers:
            logger.info('Ready')
            break
        time.sleep(iter_time_sec)
        num_iters -= 1
    logger.info('Cluster status at allotted wait time: %s of desired %s', current_workers, min_workers)


class ClusterManager:
    def __init__(self, models=None, as_worker=False):
        if models is None:
            models = pipeline.get_models()
        self.clusters = models.DaskClusters

        auth = None
        if as_worker:
            logger.info('Attempting to start gateway using worker credentials')
            worker_token = os.environ.get('WORKER_TOKEN')
            auth = dask_gateway.JupyterHubAuth(api_token=worker_token)

        self.gateway = dask_gateway.Gateway(auth=auth)

        # The api_token is associated with a set of clusters.  A cluster created with
        # an api_token can only be accessed using that api_token.  The hash of the
        # token is used in database insert/fetch, as the database is readable to
        # all users.
        api_token = self.gateway.auth.api_token
        hash_object = hashlib.md5(api_token.encode('utf-8'))

        # Using the hash of the token ensures users tokens do not leak to others
        # via inspection of the database table.
        self.api_token_hash = hash_object.hexdigest()

    def query(self):
        return self.clusters & {'api_token_hash': self.api_token_hash}

    def list_clusters(self):
        return [(c['name'], c['cluster_id']) for c in self.query().fetch(as_dict=True)]

    def get_client(self, name):
        cluster = self.get_cluster(name)
        return cluster.get_client()

    def get_or_create_client(self, name):
        cluster = self.get_or_create_cluster(name)
        return cluster.get_client()

    def get_cluster(self, name):
        cluster_id = (self.query() & {'name': name}).fetch1('cluster_id')
        cluster = self.gateway.connect(cluster_id)
        logger.info('Retreived cluster %s', cluster_id)
        return cluster

    def get_or_create_cluster(self, name):
        try:
            cluster = self.get_cluster(name)
        except dj.DataJointError:
            cluster = self.create_cluster(name)
        return cluster

    def create_cluster(self, name):
        cluster = create_cluster(name)
        try:
            self.clusters.insert1(dict(name=name, cluster_id=cluster.name, api_token_hash=self.api_token_hash))
        except dj.DataJointError:
            cluster.shutdown()

        logger.info('Successfully created cluster: %s %s', name, cluster.name)
        return cluster

    def scale_all_clusters(self, num_workers=0):
        for cluster_data in self.query().fetch(as_dict=True):
            cluster = self.gateway.connect(cluster_data['cluster_id'])
            cluster.scale(num_workers)
            logger.info('Successfully scaled cluster: %s %s', cluster_data['name'], cluster_data['cluster_id'])

    def adapt_all_clusters(self):
        for cluster_data in self.query().fetch(as_dict=True):
            name = cluster_data['name']
            cid = cluster_data['cluster_id']
            max_workers = dask_clusters.CLUSTER_MAX[name]
            cluster = self.gateway.connect(cid)
            cluster.adapt(1, max_workers)
            logger.info('Successfully adapted cluster: %s %s, 1 -> %d', name, cid, max_workers)

    def shutdown_cluster(self, name):
        cluster = self.get_cluster(name)
        cluster.shutdown()
        (self.query() & {'name': name}).delete_quick()
        logger.info('Successfully shutdown cluster: %s', name)

    def shutdown_all_clusters(self):
        for cluster in self.query().fetch(as_dict=True):
            self.gateway.stop_cluster(cluster['cluster_id'])
            (self.query() & cluster).delete_quick()
            logger.info('Successfully shutdown cluster: %s %s', cluster['name'], cluster['cluster_id'])

    def check(self):
        db_ids = set(self.query().fetch('cluster_id'))
        gw_ids = {c.name for c in self.gateway.list_clusters()}
        if db_ids != gw_ids:
            raise DaskClusterError('Database and Gateway differ (use .cull() to sync):\ndatabase: %s\ngateway: %s' %
                                   (db_ids, gw_ids))

    def cull(self):
        db_clusters = self.query().fetch(as_dict=True)
        gw_ids = {c.name for c in self.gateway.list_clusters()}

        for db_cluster in db_clusters:
            if db_cluster['cluster_id'] not in gw_ids:
                logger.info('Removing cluster from db: %s %s', db_cluster['name'], db_cluster['cluster_id'])
                (self.query() & db_cluster).delete_quick()

        db_ids = self.query().fetch('cluster_id')
        for gw_id in gw_ids:
            if gw_id not in db_ids:
                logger.info('Stopping gateway cluster: %s', gw_id)
                self.gateway.stop_cluster(gw_id)
