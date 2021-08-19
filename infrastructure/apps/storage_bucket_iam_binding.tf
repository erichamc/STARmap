resource "google_storage_bucket_iam_binding" "prod_storage" {
  bucket = "starmap-prod"
  role   = "roles/storage.objectViewer"
  members = [
    "group:${var.access_group}",
    "serviceAccount:${google_service_account.gcs_readonly.email}"
  ]
}

resource "google_storage_bucket_iam_binding" "processing_storage" {
  bucket = google_storage_bucket.starmap_processing.name
  role   = "roles/storage.objectViewer"
  members = [
    "group:${var.access_group}",
    "serviceAccount:${google_service_account.gcs_readonly.email}"
  ]
}

resource "google_storage_bucket_iam_binding" "viewer_storage" {
  bucket = google_storage_bucket.starmap_viewer.name
  role   = "roles/storage.objectViewer"
  members = concat([
    "group:${var.access_group}",
    "serviceAccount:${google_service_account.gcs_readonly.email}",
    "serviceAccount:${local.project}@appspot.gserviceaccount.com",
  ], [for u in var.access_users : "user:${u}"])
}

resource "google_storage_bucket_iam_binding" "viewer_security" {
  bucket = google_storage_bucket.starmap_viewer.name
  role   = "roles/iam.securityReviewer"
  members = [
    "serviceAccount:${local.project}@appspot.gserviceaccount.com",
  ]
}
