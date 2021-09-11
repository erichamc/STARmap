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
  value = module.prod_gke.google_container_cluster_starmap_cluster_name
}

output "google_container_cluster_starmap_cluster_location" {
  value = module.prod_gke.google_container_cluster_starmap_cluster_location
}

output "google_container_cluster_starmap_cluster_endpoint" {
  value = module.prod_gke.google_container_cluster_starmap_cluster_endpoint
}

output "google_container_cluster_starmap_cluster_certificate" {
  value = module.prod_gke.google_container_cluster_starmap_cluster_certificate
}

output "google_sql_database_instance_starmap_db_instance_name" {
  value = module.prod_gke.google_sql_database_instance_starmap_db_instance_name
}

output "google_sql_database_instance_starmap_db_instance_private_ip_address" {
  value = module.prod_gke.google_sql_database_instance_starmap_db_instance_private_ip_address
}

output "google_sql_database_instance_starmap_db_instance_public_ip_address" {
  value = module.prod_gke.google_sql_database_instance_starmap_db_instance_public_ip_address
}

output "google_sql_user_dj_user_name" {
  value = module.prod_gke.google_sql_user_dj_user_name
}

output "google_sql_user_dj_user_password" {
  value     = module.prod_gke.google_sql_user_dj_user_password
  sensitive = true
}

output "google_cloud_run_service_viewer_status_url" {
  value = module.prod_gke.google_cloud_run_service_viewer_status_url
}

output "google_compute_global_address_frontend_address" {
  value = module.prod_gke.google_compute_global_address_frontend_address
}

output "google_compute_global_address_frontend_name" {
  value = module.prod_gke.google_compute_global_address_frontend_name
}

output "google_compute_managed_ssl_certificate_frontend_name" {
  value = module.prod_gke.google_compute_managed_ssl_certificate_frontend_name
}

output "google_compute_address_jhub_address" {
  value = module.prod_gke.google_compute_address_jhub_address
}

output "google_storage_bucket_starmap_processing" {
  value = module.prod_gke.google_storage_bucket_starmap_processing
}

output "google_storage_bucket_starmap_viewer" {
  value = module.prod_gke.google_storage_bucket_starmap_viewer
}

output "google_dns_record_set_frontend_name" {
  value = module.prod_gke.google_dns_record_set_frontend_name
}

output "google_dns_record_set_jhub_name" {
  value = module.prod_gke.google_dns_record_set_jhub_name
}

output "google_dns_record_set_viewer_name" {
  value = module.prod_gke.google_dns_record_set_viewer_name
}

output "gcs_readonly_private_key" {
  value     = module.prod_gke.gcs_readonly_private_key
  sensitive = true
}

output "allowed_users" {
  value = var.allowed_users
}

output "admin_users" {
  value = var.admin_users
}
