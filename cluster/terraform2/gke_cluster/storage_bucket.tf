resource "google_storage_bucket" "starmap_raw" {
  count = var.raw_bucket == null ? 1 : 0

  name                        = "${var.cluster_name}-raw"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_processing" {
  count = var.processing_bucket == null ? 1 : 0

  name                        = "${var.cluster_name}-processing"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_viewer" {
  count = var.viewer_bucket == null ? 1 : 0

  name                        = "${var.cluster_name}-viewer"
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
