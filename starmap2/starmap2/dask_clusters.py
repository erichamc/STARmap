"""Module to create an manage dask clusers."""
import os

import dask_gateway
from datajoint.errors import DataJointError
import distributed

from starmap2 import shared_models

default_clusters = {
    'stitch': dict(
        worker_cores=1,
        worker_memory=90,
        num_gpus=1,
        stitcher=True,
    ),
    'cpu': dict(
        worker_cores=5,
        worker_memory=45,
    ),
    'io': dict(
        worker_cores=1,
        worker_memory=12,
        io_label=True,
    ),
    'cpu-1': dict(
        worker_cores=1,
        worker_memory=6,
    ),
    'gpu': dict(
        worker_cores=1,
        worker_memory=6,
        num_gpus=1,
    ),
}


class ClusterManagerError(Exception):
    pass


class ClusterManager:
    def __init__(self, gateway_address=None, models=None):
        if gateway_address is None:
            gateway_address = os.environ['STARMAP_DASK_GATEWAY']
        if models is None:
            _, models = shared_models.get_schema_from_env()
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
            raise ClusterManagerError('Database and Gateway differ (use .cull() to sync):\ndatabase: %s\ngateway: %s' %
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


def options_handler(options):
    opts = {
        "worker_cores": options.worker_cores,
        "worker_memory": int(options.worker_memory * 2**30),
        "worker_extra_container_config": {
            "volumeMounts": [{
                "mountPath": "/workdir",
                "name": "workdir"
            }],
            "env": [{
                "name": "SQS_URL",
                "value": "https://sqs.us-west-1.amazonaws.com/533153483787/starmap-igneous"
            }, {
                "name": "AWS_ACCESS_KEY_ID",
                "valueFrom": {
                    "secretKeyRef": {
                        "name": "aws-secrets",
                        "key": "AWS_ACCESS_KEY_ID"
                    }
                }
            }, {
                "name": "AWS_SECRET_ACCESS_KEY",
                "valueFrom": {
                    "secretKeyRef": {
                        "name": "aws-secrets",
                        "key": "AWS_SECRET_ACCESS_KEY"
                    }
                }
            }]
        },
        "worker_extra_pod_config": {
            "tolerations": [{
                "key": "k8s.dask.org/dedicated",
                "operator": "Equal",
                "value": "worker",
                "effect": "NoSchedule"
            }],
            "volumes": [{
                "name": "workdir",
                "emptyDir": {}
            }, {
                "name": "aws-secrets",
                "secret": {
                    "secretName": "aws-secrets"
                }
            }]
        }
    }

    if options.stitcher:
        opts["worker_cmd"] = ["dask-gateway-worker", "--no-nanny"]

        if "resources" not in opts["worker_extra_container_config"]:
            opts["worker_extra_container_config"]["resources"] = {"limits": {}, "requests": {}}
        opts["worker_extra_container_config"]["resources"]["limits"]["cpu"] = 14
        opts["worker_extra_container_config"]["resources"]["requests"]["cpu"] = 14

        opts["worker_extra_pod_config"]["tolerations"].append({
            "key": "starmap.org/role",
            "operator": "Equal",
            "value": "stitcher",
            "effect": "NoSchedule"
        })

        opts["worker_extra_pod_config"]["affinity"] = {
            "requiredDuringSchedulingIgnoredDuringExecution": {
                "nodeSelectorTerms": [{
                    "matchExpressions": [{
                        "key": "starmap.org/node-purpose",
                        "operator": "In",
                        "values": ["igneous"]
                    }]
                }]
            }
        }

    if options.num_gpus > 0:
        if "resources" not in opts["worker_extra_container_config"]:
            opts["worker_extra_container_config"]["resources"] = {"limits": {}, "requests": {}}
        opts["worker_extra_container_config"]["resources"]["limits"]["nvidia.com/gpu"] = options.num_gpus
        opts["worker_extra_container_config"]["resources"]["requests"]["nvidia.com/gpu"] = options.num_gpus
    return opts
