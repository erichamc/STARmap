locals {
  cluster_config = {
    DASK_CLUSTERS               = file("${path.module}/dask_clusters_config.json")
    DASK_TABLE_JOIN             = file("${path.module}/dask_table_join_config.json")
    DASK_GATEWAY__ADDRESS       = "http://proxy-http:8000/services/dask-gateway"
    DASK_GATEWAY__AUTH__TYPE    = "jupyterhub"
    DASK_GATEWAY__PROXY_ADDRESS = "gateway://traefik-${helm_release.daskhub.name}-dask-gateway:80"
    PROCESSING_PATH             = "gs://${var.gcs_bucket_processing}"
    VISUALIZATION_PATH          = "gs://${var.gcs_bucket_viewer}"
  }
}

resource "random_id" "cluster_config" {
  byte_length = 4
  keepers     = local.cluster_config
}

# The config is expected to change during normal running as the cluster
# parameters are tweaked.  The use of a random suffix based on the config
# data will cause a pod mounting this config_map to restart when the config
# is changed.
resource "kubernetes_config_map" "cluster_config" {
  metadata {
    name      = "cluster-config-${random_id.cluster_config.hex}"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = random_id.cluster_config.keepers
}
