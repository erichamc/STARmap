output "google_dns_managed_zone_dns_zone_name_servers" {
  value = google_dns_managed_zone.dns_zone.name_servers
}

output "google_dns_managed_zone_dns_zone_name" {
  value = google_dns_managed_zone.dns_zone.name
}

output "google_dns_managed_zone_dns_zone_dns_name" {
  value = google_dns_managed_zone.dns_zone.dns_name
}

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

output "google_container_cluster_starmap_cluster_name" {
  value = module.starmap_20210619.google_container_cluster_starmap_cluster_name
}

output "google_container_cluster_starmap_cluster_location" {
  value = module.starmap_20210619.google_container_cluster_starmap_cluster_location
}

output "google_compute_network_starmap_network_self_link" {
  value = module.starmap_20210619.google_compute_network_starmap_network_self_link
}

output "google_sql_database_instance_starmap_db_instance_name" {
  value = module.starmap_20210619.google_sql_database_instance_starmap_db_instance_name
}

output "google_sql_database_instance_starmap_db_instance_private_ip_address" {
  value = module.starmap_20210619.google_sql_database_instance_starmap_db_instance_private_ip_address
}

output "google_sql_database_instance_starmap_db_instance_public_ip_address" {
  value = module.starmap_20210619.google_sql_database_instance_starmap_db_instance_public_ip_address
}

output "starmap_image_tag" {
  value = var.starmap_image_tag
}

output "helm_release_daskhub_metadata_version" {
  value = module.starmap_20210619.helm_release_daskhub_metadata_version
}

output "helm_release_daskhub_metadata_app_version" {
  value = module.starmap_20210619.helm_release_daskhub_metadata_app_version
}

output "kubernetes_horizontal_pod_autoscaler_igneous_cpu_target_utilization" {
  value = module.starmap_20210619.kubernetes_horizontal_pod_autoscaler_igneous_cpu_target_utilization
}

output "google_cloud_run_service_viewer_status_url" {
  value = module.starmap_20210619.google_cloud_run_service_viewer_status_url
}

output "google_compute_global_address_frontend_address" {
  value = module.starmap_20210619.google_compute_global_address_frontend_address
}

output "google_compute_address_jhub_address" {
  value = module.starmap_20210619.google_compute_address_jhub_address
}

output "google_storage_bucket_starmap_processing" {
  value = module.starmap_20210619.google_storage_bucket_starmap_processing
}

output "google_storage_bucket_starmap_viewer" {
  value = module.starmap_20210619.google_storage_bucket_starmap_viewer
}

output "google_sql_user_dj_user_name" {
  value = module.starmap_20210619.google_sql_user_dj_user_name
}

output "google_sql_user_dj_user_password" {
  value     = module.starmap_20210619.google_sql_user_dj_user_password
  sensitive = true
}

output "google_dns_record_set_frontend_name" {
  value = module.starmap_20210619.google_dns_record_set_frontend_name
}

output "google_dns_record_set_jhub_name" {
  value = module.starmap_20210619.google_dns_record_set_jhub_name
}

output "google_dns_record_set_viewer_name" {
  value = module.starmap_20210619.google_dns_record_set_viewer_name
}

output "aws_sqs_queue_igneous_queue_id" {
  value = module.starmap_20210619.aws_sqs_queue_igneous_queue_id
}
