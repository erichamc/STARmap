output "cluster_name" {
  value = google_container_cluster.starmap_cluster.name
}

output "cluster_location" {
  value = google_container_cluster.starmap_cluster.location
}

output "db_instance_name" {
  value = google_sql_database_instance.starmap_db_instance.name
}

output "db_instance_private_ip" {
  value = google_sql_database_instance.starmap_db_instance.private_ip_address
}

output "db_instance_public_ip" {
  value = google_sql_database_instance.starmap_db_instance.public_ip_address
}

output "db_user_name" {
  value = google_sql_user.dj_user.name
}

output "db_user_password" {
  value     = google_sql_user.dj_user.password
  sensitive = true
}

output "viewer_status_url" {
  value = google_cloud_run_service.viewer.status.0.url
}

output "frontend_address_name" {
  value = google_compute_global_address.frontend.name
}

output "ssl_certificate_frontend" {
  value = google_compute_managed_ssl_certificate.frontend.name
}

output "jhub_address" {
  value = google_compute_address.jhub.address
}

output "gcs_bucket_processing" {
  value = google_storage_bucket.starmap_processing.name
}

output "gcs_bucket_viewer" {
  value = google_storage_bucket.starmap_viewer.name
}


output "dns_jhub" {
  value = trimsuffix(google_dns_record_set.jhub.name, ".")
}

output "dns_viewer" {
  value = trimsuffix(google_dns_record_set.viewer.name, ".")
}

output "gcs_readonly_private_key" {
  value     = google_service_account_key.gcs_readonly.private_key
  sensitive = true
}
