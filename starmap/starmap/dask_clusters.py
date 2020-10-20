"""Module to create an manage dask clusers."""
import time

import dask_gateway
import datajoint as dj

from starmap import shared_models


class DaskClusterError(Exception):
    pass


CLUSTER_OPTIONS = {
    'io': dict(worker_cores=1, reserved_cores=1, worker_memory=20, affinity_label='io'),
    'io_plus': dict(worker_cores=1, reserved_cores=3.2, worker_memory=20, affinity_label='io'),
    'cpu_2_20': dict(worker_cores=2, reserved_cores=2, worker_memory=20),
    'cpu_2_180': dict(worker_cores=2, reserved_cores=2, worker_memory=180),
    'cpu_8_180': dict(worker_cores=8, reserved_cores=8, worker_memory=180),
    'gpu_90': dict(worker_cores=1, reserved_cores=1, worker_memory=90, num_gpus=1),
    'gpu_20': dict(worker_cores=1, reserved_cores=1, worker_memory=20, num_gpus=1),
    'stitch': dict(worker_cores=1, reserved_cores=15, worker_memory=90, num_gpus=1, affinity_label='stitcher'),
}


def create_cluster(kind=None, worker_options=None):
    if kind is None and worker_options is None:
        raise DaskClusterError('Need to specify one of `kind` or `worker_options`')
    if kind is not None and worker_options is not None:
        raise DaskClusterError('Cannot specify both `kind` and `worker_options`')

    if kind:
        if kind not in CLUSTER_OPTIONS:
            raise DaskClusterError('Unknown dask cluster kind %s.  Should be one of %s' %
                                   (kind, list(CLUSTER_OPTIONS.keys())))
        worker_options = CLUSTER_OPTIONS[kind]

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
            print('Ready')
            break
        time.sleep(iter_time_sec)
        num_iters -= 1
    print('Cluster status at allotted wait time: %s of desired %s' % (current_workers, min_workers))


class ClusterManager:
    def __init__(self, models=None):
        if models is None:
            models = shared_models.get_models()
        self.models = models
        self.gateway = dask_gateway.Gateway()

    def list_clusters(self):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address}
        return [(c['name'], c['cluster_id']) for c in query.fetch(as_dict=True)]

    def get_client(self, name):
        cluster = self.get_cluster(name)
        return cluster.get_client()

    def get_or_create_client(self, name):
        cluster = self.get_or_create_cluster(name)
        return cluster.get_client()

    def get_cluster(self, name):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address, 'name': name}
        cluster_id = query.fetch1('cluster_id')
        return self.gateway.connect(cluster_id)

    def get_or_create_cluster(self, name):
        try:
            cluster = self.get_cluster(name)
        except dj.DataJointError:
            cluster = self.create_cluster(name)
        return cluster

    def create_cluster(self, name):
        cluster = create_cluster(name)
        try:
            self.models.DaskClusters.insert1(
                dict(name=name, gateway_address=self.gateway.address, cluster_id=cluster.name))
        except dj.DataJointError:
            cluster.shutdown()

        print('Successfully created cluster: %s %s' % (name, cluster.name))
        return cluster

    def scale_down_all_clusters(self):
        query = self.models.DaskClusters & {'gateway_address': self.gateway.address}
        for cluster_data in query.fetch(as_dict=True):
            cluster = self.gateway.connect(cluster_data['cluster_id'])
            cluster.scale(0)
            print('Successfully scaled down cluster: %s %s' % (cluster_data['name'], cluster_data['cluster_id']))

    def shutdown_cluster(self, name):
        cluster = self.get_cluster(name)
        cluster.shutdown()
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
