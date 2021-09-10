locals {
  dask_cluster_config = {
    DASK_CLUSTERS   = file("${path.module}/dask_clusters_config.json")
    DASK_TABLE_JOIN = file("${path.module}/dask_table_join_config.json")
  }
}

resource "random_id" "dask_cluster_config" {
  byte_length = 4
  keepers     = local.dask_cluster_config
}

# The dask config is expected to change during normal running as the cluster
# parameters are tweaked.  The use of a random suffix based on the config
# data will cause a pod mounting this config_map to restart when the config
# is changed.
resource "kubernetes_config_map" "dask_cluster_config" {
  metadata {
    name      = "dask-cluster-config-${random_id.dask_cluster_config.hex}"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = random_id.dask_cluster_config.keepers
}

resource "kubernetes_config_map" "output_directory_config" {
  metadata {
    name      = "output-directory-config"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    PROCESSING_PATH    = "gs://${data.terraform_remote_state.cluster.outputs.google_storage_bucket_starmap_processing}"
    VISUALIZATION_PATH = "gs://${data.terraform_remote_state.cluster.outputs.google_storage_bucket_starmap_viewer}"
  }
}

resource "kubernetes_config_map" "dask_gateway_config" {
  metadata {
    name      = "dask-gateway-config"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    DASK_GATEWAY__ADDRESS       = "http://proxy-http:8000/services/dask-gateway"
    DASK_GATEWAY__AUTH__TYPE    = "jupyterhub"
    DASK_GATEWAY__PROXY_ADDRESS = "gateway://traefik-${helm_release.daskhub.name}-dask-gateway:80"
  }
}
