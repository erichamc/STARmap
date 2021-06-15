resource "google_storage_bucket" "starmap_raw" {
  location                    = var.cluster_region
  name                        = "${var.cluster_name}-raw"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_processing" {
  location                    = var.cluster_region
  name                        = "${var.cluster_name}-processing"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "starmap_viewer" {
  location                    = var.cluster_region
  name                        = "${var.cluster_name}-viewer"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"

  cors {
    max_age_seconds = "3600"
    method          = ["GET", "HEAD"]
    origin = [
      "http://localhost:80",
      "http://localhost:8080",
      "https://${var.project}.appspot.com",
      "http://${var.project}.appspot.com",
    ]
    response_header = ["Content-Type"]
  }
}
