output "google_storage_bucket_starmap_raw" {
  value = google_storage_bucket.starmap_raw.name
}

output "google_storage_bucket_starmap_processing" {
  value = google_storage_bucket.starmap_processing.name
}

output "google_storage_bucket_starmap_viewer" {
  value = google_storage_bucket.starmap_viewer.name
}

output "google_sql_database_instance_starmap_db_instance_private_ip_address" {
  value = google_sql_database_instance.starmap_db_instance.private_ip_address
}

output "google_sql_database_instance_starmap_db_instance_public_ip_address" {
  value = google_sql_database_instance.starmap_db_instance.public_ip_address
}

output "google_sql_database_prod_starmap_name" {
  value = google_sql_database.prod_starmap.name
}

output "google_compute_address_frontend_address" {
  value = google_compute_address.frontend.address
}

output "google_compute_address_jhub_address" {
  value = google_compute_address.jhub.address
}

output "google_compute_address_viewer_address" {
  value = google_compute_address.viewer.address
}
