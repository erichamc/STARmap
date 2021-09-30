resource "google_storage_bucket_iam_binding" "prod_storage" {
  bucket = var.prod_bucket
  role   = "roles/storage.objectViewer"
  members = concat(
    [
      "serviceAccount:${google_service_account.gcs_readonly.email}"
    ],
    [for u in var.allowed_users : "user:${u}"]
  )
}

resource "google_storage_bucket_iam_binding" "prod_storage_admin" {
  bucket = var.prod_bucket
  role   = "roles/storage.objectAdmin"
  members = concat(
    [
      "serviceAccount:${google_service_account.gcs_readwrite.email}"
    ],
    [for u in var.admin_users : "user:${u}"]
  )
}

resource "google_storage_bucket_iam_binding" "processing_storage" {
  bucket = google_storage_bucket.starmap_processing.name
  role   = "roles/storage.objectViewer"
  members = concat(
    [
      "serviceAccount:${google_service_account.gcs_readonly.email}"
    ],
    [for u in var.allowed_users : "user:${u}"]
  )
}

resource "google_storage_bucket_iam_binding" "processing_storage_admin" {
  bucket = google_storage_bucket.starmap_processing.name
  role   = "roles/storage.objectAdmin"
  members = concat(
    [
      "serviceAccount:${google_service_account.gcs_readwrite.email}"
    ],
    [for u in var.admin_users : "user:${u}"]
  )
}

# NOTE: Neuroglancer cannot due lookups in Google Groups, so if a
# Google Group is used for authentication, the users will still
# need to be listed here.
resource "google_storage_bucket_iam_binding" "viewer_storage" {
  bucket = google_storage_bucket.starmap_viewer.name
  role   = "roles/storage.objectViewer"
  members = concat(
    [
      "serviceAccount:${google_service_account.gcs_readonly.email}",
      "serviceAccount:${var.project}@appspot.gserviceaccount.com",
    ],
    [for u in var.allowed_users : "user:${u}"]
  )
}

resource "google_storage_bucket_iam_binding" "viewer_storage_admin" {
  bucket = google_storage_bucket.starmap_viewer.name
  role   = "roles/storage.objectAdmin"
  members = concat(
    [
      "serviceAccount:${google_service_account.gcs_readwrite.email}",
    ],
    [for u in var.admin_users : "user:${u}"]
  )
}

# Needed for Neuroglancer's authentication server.
resource "google_storage_bucket_iam_binding" "viewer_security" {
  bucket = google_storage_bucket.starmap_viewer.name
  role   = "roles/iam.securityReviewer"
  members = [
    "serviceAccount:${var.project}@appspot.gserviceaccount.com",
  ]
}
