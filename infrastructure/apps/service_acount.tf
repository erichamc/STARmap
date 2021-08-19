resource "google_service_account" "gcs_readonly" {
  account_id   = "gcs-ro-${local.cluster_name}"
  display_name = "GCS Readonly Service Account"
}

resource "google_service_account_key" "gcs_readonly" {
  service_account_id = google_service_account.gcs_readonly.name
}
