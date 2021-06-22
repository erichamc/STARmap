module "dask_cluster_config" {
  source    = "./updating_config_map"
  name      = "dask-cluster-config"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    DASK_CLUSTERS   = file("${path.module}/dask_clusters_config.json")
    DASK_TABLE_JOIN = file("${path.module}/dask_table_join_config.json")
  }
}

module "output_directory_config" {
  source    = "./updating_config_map"
  name      = "output-directory-config"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    PROCESSING_PATH    = data.terraform_remote_state.gke_cluster.outputs.google_storage_bucket_starmap_processing
    VISUALIZATION_PATH = data.terraform_remote_state.gke_cluster.outputs.google_storage_bucket_starmap_viewer
  }
}

module "dask_gateway_config" {
  source    = "./updating_config_map"
  name      = "dask-gateway-config"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    DASK_GATEWAY__ADDRESS       = "http://proxy-http:8000/services/dask-gateway"
    DASK_GATEWAY__AUTH__TYPE    = "jupyterhub"
    DASK_GATEWAY__PROXY_ADDRESS = "gateway://traefik-${helm_release.daskhub.name}-dask-gateway:80"
  }
}
