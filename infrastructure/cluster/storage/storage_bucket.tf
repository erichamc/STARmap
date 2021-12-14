resource "google_storage_bucket" "starmap_processing" {
  name                        = "${var.cluster_name}-processing"
  location                    = var.cluster_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  force_destroy               = var.force_destroy
}

resource "google_storage_bucket" "starmap_viewer" {
  name                        = "${var.cluster_name}-viewer"
  location                    = var.cluster_region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  force_destroy               = var.force_destroy
}
