output "google_compute_address_frontend_address" {
  value = google_compute_address.frontend.address
}

output "google_compute_address_jhub_address" {
  value = google_compute_address.jhub.address
}

output "google_cloud_run_service_viewer_status_url" {
  value = google_cloud_run_service.viewer.status.0.url
}

output "google_cloud_run_domain_mapping_viewer_name" {
  value = google_cloud_run_domain_mapping.viewer.name
}
