resource "google_storage_bucket" "starmap_processing" {
  name                        = "${local.cluster_name}-processing"
  location                    = data.terraform_remote_state.cluster.outputs.cluster_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_viewer" {
  name                        = "${local.cluster_name}-viewer"
  location                    = data.terraform_remote_state.cluster.outputs.cluster_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}
