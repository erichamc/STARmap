output "cluster_name" {
  value = google_container_cluster.starmap_cluster.name
}

output "cluster_location" {
  value = google_container_cluster.starmap_cluster.location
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

output "dns_jhub" {
  value = trimsuffix(google_dns_record_set.jhub.name, ".")
}

output "dns_viewer" {
  value = trimsuffix(google_dns_record_set.viewer.name, ".")
}
