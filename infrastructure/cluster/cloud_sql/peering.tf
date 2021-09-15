# Peering required for private IP use with Cloud SQL.

resource "google_compute_global_address" "google_managed_services" {
  address_type  = "INTERNAL"
  description   = "IP Range for peer networks."
  name          = "google-managed-services-${var.cluster_name}"
  network       = var.network_id
  prefix_length = "20"
  purpose       = "VPC_PEERING"
}

resource "google_service_networking_connection" "private_vpc_connection" {
  network                 = var.network_id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.google_managed_services.name]
}
