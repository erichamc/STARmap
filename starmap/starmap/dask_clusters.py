"""Module to create an manage dask clusers."""
import os
import time

import dask_gateway
from datajoint.errors import DataJointError
import distributed

from starmap import shared_models


class DaskClusterError(Exception):
    pass


def create_cluster(num_workers, kind=None, worker_options=None, worker_frac=None):
    if kind is None and worker_options is None:
        raise DaskClusterError('Need to specify one of `kind` or `worker_options`')
    if kind is not None and worker_options is not None:
        raise DaskClusterError('Cannot specify both `kind` and `worker_options`')

    if kind:
        cluster_options = {
            'io': dict(worker_cores=1, reserved_cores=1, worker_memory=20, affinity_label='io'),
            'io+': dict(worker_cores=1, reserved_cores=3.2, worker_memory=20, affinity_label='io'),
            'cpu-2-20': dict(worker_cores=2, reserved_cores=2, worker_memory=20),
            'cpu-2-180': dict(worker_cores=2, reserved_cores=2, worker_memory=180),
            'cpu-8-180': dict(worker_cores=8, reserved_cores=8, worker_memory=180),
            'gpu': dict(worker_cores=1, reserved_cores=1, worker_memory=90, num_gpus=1),
            'stitch': dict(worker_cores=1, reserved_cores=15, worker_memory=90, num_gpus=1, affinity_label='stitcher'),
        }
        if kind not in cluster_options:
            raise DaskClusterError('Unknown dask cluster kind %s.  Should be one of %s' %
                                   (kind, list(cluster_options.keys())))
        worker_options = cluster_options[kind]

    gateway_address = os.environ['STARMAP_DASK_GATEWAY']
    gateway = dask_gateway.Gateway(gateway_address)
    options = gateway.cluster_options()

    for key, value in worker_options.items():
        options[key] = value

    cluster = gateway.new_cluster(options, shutdown_on_close=False)
    cluster.scale(num_workers)

    if worker_frac:
        min_workers = num_workers * worker_frac
        cluster_wait(cluster, min_workers)

    return cluster


def cluster_wait(cluster, min_workers, wait_time_sec=600, iter_time_sec=10):
    num_iters = wait_time_sec // iter_time_sec
    while num_iters > 0:
        current_workers = len(cluster.scheduler_info['workers'])
        if current_workers >= min_workers:
            print('Ready')
            break
        time.sleep(iter_time_sec)
        num_iters -= 1
    print('Cluster status at allotted wait time: %s of desired %s' % (current_workers, min_workers))


class ClusterManager:
    def __init__(self, gateway_address=None, models=None):
        if gateway_address is None:
            gateway_address = os.environ['STARMAP_DASK_GATEWAY']
        if models is None:
            models = shared_models.get_models()
        self.models = models
        self.gateway = dask_gateway.Gateway(gateway_address)

    def list_clusters(self):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address}
        return [(c['name'], c['cluster_id']) for c in query.fetch(as_dict=True)]

    def get_cluster(self, name):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address, 'name': name}
        cluster_id = query.fetch1('cluster_id')
        return self.gateway.connect(cluster_id)

    def get_client(self, name):
        cluster = self.get_cluster(name)
        return distributed.Client(cluster)

    def create_clusters(self, name_to_params_dct):
        clusters = []
        for name, params in name_to_params_dct.items():
            clusters.append(self.create_cluster(name, **params))
        return clusters

    def create_cluster(self, name, **kwargs):
        options = self.gateway.cluster_options()
        for key, value in kwargs.items():
            options[key] = value
        cluster = self.gateway.new_cluster(options, shutdown_on_close=False)
        cluster.adapt()
        try:
            self.models.DaskClusters.insert1(
                dict(name=name, gateway_address=self.gateway.address, cluster_id=cluster.name))
        except DataJointError:
            cluster.shutdown()

        print('Successfully created cluster: %s %s' % (name, cluster.name))
        return cluster

    def shutdown_cluster(self, name):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address, 'name': name}
        cluster_id = query.fetch1('cluster_id')
        self.gateway.stop_cluster(cluster_id)
        (self.models.DaskClusters & {'gateway_address': self.gateway.address, 'name': name}).delete_quick()
        print('Successfully shutdown cluster: %s' % name)

    def shutdown_all_clusters(self):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address}
        for cluster in query.fetch(as_dict=True):
            self.gateway.stop_cluster(cluster['cluster_id'])
            (self.models.DaskClusters & cluster).delete_quick()
            print('Successfully shutdown cluster: %s %s' % (cluster['name'], cluster['cluster_id']))

    def check(self):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address}
        db_ids = set(query.fetch('cluster_id'))
        gw_ids = {c.name for c in self.gateway.list_clusters()}
        if db_ids != gw_ids:
            raise DaskClusterError('Database and Gateway differ (use .cull() to sync):\ndatabase: %s\ngateway: %s' %
                                   (db_ids, gw_ids))

    def cull(self):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address}
        db_clusters = query.fetch(as_dict=True)

        gw_ids = {c.name for c in self.gateway.list_clusters()}

        for db_cluster in db_clusters:
            if db_cluster['cluster_id'] not in gw_ids:
                print('Removing cluster from db: %s %s' % (db_cluster['name'], db_cluster['cluster_id']))
                (self.models.DaskClusters & db_cluster).delete_quick()

        db_ids = query.fetch('cluster_id')
        for gw_id in gw_ids:
            if gw_id not in db_ids:
                print('Stopping gateway cluster: %s' % gw_id)
                self.gateway.stop_cluster(gw_id)
