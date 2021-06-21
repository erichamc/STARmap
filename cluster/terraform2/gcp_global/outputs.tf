output "google_cloud_run_service_viewer_status_url" {
  value = google_cloud_run_service.viewer.status.0.url
}

output "google_cloud_run_domain_mapping_viewer_name" {
  value = google_cloud_run_domain_mapping.viewer.name
}

output "google_dns_managed_zone_viewer_name_servers" {
  value = google_dns_managed_zone.viewer.name_servers
}

output "google_dns_managed_zone_viewer_name" {
  value = google_dns_managed_zone.viewer.name
}

output "google_dns_managed_zone_viewer_dns_name" {
  value = google_dns_managed_zone.viewer.dns_name
}
