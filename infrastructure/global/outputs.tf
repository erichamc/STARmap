output "project" {
  value = var.project
}

output "google_dns_managed_zone_dns_zone_name_servers" {
  value = google_dns_managed_zone.dns_zone.name_servers
}

output "google_dns_managed_zone_dns_zone_name" {
  value = google_dns_managed_zone.dns_zone.name
}

output "google_dns_managed_zone_dns_zone_dns_name" {
  value = google_dns_managed_zone.dns_zone.dns_name
}
