output "project" {
  value = var.project
}

output "allowed_users" {
  value = var.allowed_users
}

output "admin_users" {
  value = var.admin_users
}

output "cluster_region" {
  value = var.cluster_region
}

output "cluster_zone" {
  value = var.cluster_zone
}

output "dns_zone_name_servers" {
  value = google_dns_managed_zone.dns_zone.name_servers
}

output "network_name" {
  value = module.prod_network.network_name
}

output "db_name" {
  value = module.prod_db.db_name
}

output "db_instance_private_ip" {
  value = module.prod_db.db_instance_private_ip
}

output "db_instance_public_ip" {
  value = module.prod_db.db_instance_public_ip
}

output "db_user_name" {
  value = module.prod_db.db_user_name
}

output "db_user_password" {
  value     = module.prod_db.db_user_password
  sensitive = true
}

output "gcs_bucket_data" {
  value = var.prod_bucket
}

output "gcs_bucket_processing" {
  value = module.prod_storage.gcs_bucket_processing
}

output "gcs_bucket_viewer" {
  value = module.prod_storage.gcs_bucket_viewer
}

output "gcs_readonly_private_key" {
  value     = module.prod_storage.gcs_readonly_private_key
  sensitive = true
}

output "gcs_readwrite_private_key" {
  value     = module.prod_storage.gcs_readwrite_private_key
  sensitive = true
}

output "gcs_readonly_email" {
  value = module.prod_storage.gcs_readonly_email
}

output "cluster_name" {
  value = module.prod_gke.cluster_name
}

output "cluster_location" {
  value = module.prod_gke.cluster_location
}

output "frontend_address_name" {
  value = module.prod_gke.frontend_address_name
}

output "ssl_certificate_frontend" {
  value = module.prod_gke.ssl_certificate_frontend
}

output "jhub_address" {
  value = module.prod_gke.jhub_address
}

output "dns_jhub" {
  value = module.prod_gke.dns_jhub
}

output "dns_viewer" {
  value = module.prod_gke.dns_viewer
}
