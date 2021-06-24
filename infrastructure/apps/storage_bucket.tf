resource "google_storage_bucket" "starmap_raw" {
  count = var.raw_bucket == null ? 1 : 0

  name                        = "${local.cluster_name}-raw"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_processing" {
  count = var.processing_bucket == null ? 1 : 0

  name                        = "${local.cluster_name}-processing"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_viewer" {
  count = var.viewer_bucket == null ? 1 : 0

  name                        = "${local.cluster_name}-viewer"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"

  cors {
    max_age_seconds = "3600"
    method          = ["GET", "HEAD"]
    origin = [
      "http://localhost:80",
      "http://localhost:8080",
      var.ngauth_server,
    ]
    response_header = ["Content-Type"]
  }
}

locals {
  bucket_starmap_raw        = "gs://${var.raw_bucket != null ? var.raw_bucket : google_storage_bucket.starmap_raw.0.name}"
  bucket_starmap_processing = "gs://${var.processing_bucket != null ? var.processing_bucket : google_storage_bucket.starmap_processing.0.name}"
  bucket_starmap_viewer     = "gs://${var.viewer_bucket != null ? var.viewer_bucket : google_storage_bucket.starmap_viewer.0.name}"
}
