output "project" {
  value = var.project
}

output "cluster_name" {
  value = var.cluster_name
}

output "cluster_region" {
  value = var.cluster_region
}

output "cluster_zone" {
  value = var.cluster_zone
}

output "google_storage_bucket_starmap_raw" {
  value = "gs://${var.raw_bucket != null ? var.raw_bucket : google_storage_bucket.starmap_raw.0.name}"
}

output "google_storage_bucket_starmap_processing" {
  value = "gs://${var.processing_bucket != null ? var.processing_bucket : google_storage_bucket.starmap_processing.0.name}"
}

output "google_storage_bucket_starmap_viewer" {
  value = "gs://${var.viewer_bucket != null ? var.viewer_bucket : google_storage_bucket.starmap_viewer.0.name}"
}

output "google_sql_database_instance_starmap_db_instance_name" {
  value = google_sql_database_instance.starmap_db_instance.name
}

output "google_sql_database_instance_starmap_db_instance_private_ip_address" {
  value = google_sql_database_instance.starmap_db_instance.private_ip_address
}

output "google_sql_database_instance_starmap_db_instance_public_ip_address" {
  value = google_sql_database_instance.starmap_db_instance.public_ip_address
}

output "google_sql_user_dj_user_name" {
  value = google_sql_user.dj_user.name
}

output "google_sql_user_dj_user_password" {
  value     = google_sql_user.dj_user.password
  sensitive = true
}

output "google_container_cluster_starmap_cluster_name" {
  value = google_container_cluster.starmap_cluster.name
}

output "google_container_cluster_starmap_cluster_location" {
  value = google_container_cluster.starmap_cluster.location
}

output "google_compute_address_frontend_address" {
  value = google_compute_address.frontend.address
}

output "google_compute_address_jhub_address" {
  value = google_compute_address.jhub.address
}

output "google_dns_record_set_frontend_name" {
  value = trimsuffix(google_dns_record_set.frontend.name, ".")
}

output "google_dns_record_set_jhub_name" {
  value = trimsuffix(google_dns_record_set.jhub.name, ".")
}

output "google_dns_record_set_viewer_name" {
  value = trimsuffix(google_dns_record_set.viewer.name, ".")
}
