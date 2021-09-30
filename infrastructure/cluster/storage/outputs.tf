output "gcs_bucket_processing" {
  value = google_storage_bucket.starmap_processing.name
}

output "gcs_bucket_viewer" {
  value = google_storage_bucket.starmap_viewer.name
}

output "gcs_readonly_private_key" {
  value     = google_service_account_key.gcs_readonly.private_key
  sensitive = true
}

output "gcs_readonly_email" {
  value = google_service_account.gcs_readonly.email
}

output "gcs_readwrite_private_key" {
  value     = google_service_account_key.gcs_readwrite.private_key
  sensitive = true
}
