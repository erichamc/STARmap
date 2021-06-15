# Required for private IP use with Cloud SQL
resource "google_compute_global_address" "google_managed_services" {
  address_type  = "INTERNAL"
  description   = "IP Range for peer networks."
  name          = "google-managed-services-${var.cluster_name}"
  network       = google_compute_network.starmap_network.id
  prefix_length = "20"
  purpose       = "VPC_PEERING"
}

resource "google_service_networking_connection" "private_vpc_connection" {
  network                 = google_compute_network.starmap_network.self_link
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.google_managed_services.name]
}

# resource "google_service_networking_connection" "private_vpc_connection2" {
#   network                 = google_compute_network.starmap_network.self_link
#   service                 = "cloudsql.mysql.googleapis.com"
#   reserved_peering_ranges = [google_compute_global_address.google_managed_services.name]
# }
