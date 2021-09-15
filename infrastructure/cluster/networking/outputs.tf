output "network_id" {
  value = google_compute_network.starmap_network.id
}

output "subnetwork_id" {
  value = google_compute_subnetwork.starmap_subnetwork.id
}
