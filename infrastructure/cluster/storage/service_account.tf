resource "google_service_account" "gcs_readonly" {
  account_id   = "gcs-ro-${var.cluster_name}"
  display_name = "GCS Readonly Service Account"
}

resource "google_service_account_key" "gcs_readonly" {
  service_account_id = google_service_account.gcs_readonly.name
}

resource "google_service_account" "gcs_readwrite" {
  account_id   = "gcs-rw-${var.cluster_name}"
  display_name = "GCS Readwrite Service Account"
}

resource "google_service_account_key" "gcs_readwrite" {
  service_account_id = google_service_account.gcs_readwrite.name
}
