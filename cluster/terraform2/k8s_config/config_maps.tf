resource "kubernetes_config_map" "dask_cluster_config" {
  metadata {
    name      = "dask-cluster-config"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    DASK_CLUSTERS   = file("${path.module}/dask_clusters_config.json")
    DASK_TABLE_JOIN = file("${path.module}/dask_table_join_config.json")
  }
}

resource "kubernetes_config_map" "output_directory_config" {
  metadata {
    name      = "output-directory-config"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    PROCESSING_PATH    = data.terraform_remote_state.gke_cluster.outputs.google_storage_bucket_starmap_processing
    VISUALIZATION_PATH = data.terraform_remote_state.gke_cluster.outputs.google_storage_bucket_starmap_viewer
  }
}

# TODO: Is there a config map provided by dask gateway with all of this?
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
