output "project" {
  value = local.project
}

output "cluster_region" {
  value = var.cluster_region
}

output "cluster_zone" {
  value = var.cluster_zone
}

output "starmap_image_tag" {
  value = var.starmap_image_tag
}

output "google_container_cluster_starmap_cluster_name" {
  value = google_container_cluster.starmap_cluster.name
}

output "google_container_cluster_starmap_cluster_location" {
  value = google_container_cluster.starmap_cluster.location
}

output "google_container_cluster_starmap_cluster_endpoint" {
  value = google_container_cluster.starmap_cluster.endpoint
}

output "google_container_cluster_starmap_cluster_certificate" {
  value = google_container_cluster.starmap_cluster.master_auth[0].cluster_ca_certificate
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

output "google_cloud_run_service_viewer_status_url" {
  value = google_cloud_run_service.viewer.status.0.url
}

output "google_compute_global_address_frontend_address" {
  value = google_compute_global_address.frontend.address
}

output "google_compute_global_address_frontend_name" {
  value = google_compute_global_address.frontend.name
}

output "google_compute_managed_ssl_certificate_frontend_name" {
  value = google_compute_managed_ssl_certificate.frontend.name
}

output "google_compute_address_jhub_address" {
  value = google_compute_address.jhub.address
}

output "google_storage_bucket_starmap_processing" {
  value = google_storage_bucket.starmap_processing.name
}

output "google_storage_bucket_starmap_viewer" {
  value = google_storage_bucket.starmap_viewer.name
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

output "kubernetes_secret_gcs_readonly_private_key" {
  value     = google_service_account_key.gcs_readonly.private_key
  sensitive = true
}

output "allowed_users" {
  value = var.allowed_users
}

output "admin_users" {
  value = var.admin_users
}
