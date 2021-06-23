output "db_name" {
  value = google_sql_database.starmap_db.name
}

output "starmap_image_tag" {
  value = var.starmap_image_tag
}

output "helm_release_daskhub_metadata_version" {
  value = helm_release.daskhub.metadata.0.version
}

output "helm_release_daskhub_metadata_app_version" {
  value = helm_release.daskhub.metadata.0.app_version
}

output "kubernetes_horizontal_pod_autoscaler_igneous_cpu_target_utilization" {
  value = kubernetes_horizontal_pod_autoscaler.igneous.spec.0.metric.0.resource.0.target.0.average_utilization
}

output "google_cloud_run_service_viewer_status_url" {
  value = google_cloud_run_service.viewer.status.0.url
}

output "google_compute_address_frontend_address" {
  value = google_compute_address.frontend.address
}

output "google_compute_address_jhub_address" {
  value = google_compute_address.jhub.address
}

output "google_storage_bucket_starmap_raw" {
  value = local.bucket_starmap_raw
}

output "google_storage_bucket_starmap_processing" {
  value = local.bucket_starmap_processing
}

output "google_storage_bucket_starmap_viewer" {
  value = local.bucket_starmap_viewer
}

output "google_sql_user_dj_user_name" {
  value = google_sql_user.dj_user.name
}

output "google_sql_user_dj_user_password" {
  value     = google_sql_user.dj_user.password
  sensitive = true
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

output "aws_sqs_queue_igneous_queue_id" {
  value = aws_sqs_queue.igneous_queue.id
}
