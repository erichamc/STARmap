# The CIDR range taken from a cluster created via the API with default values.
resource "google_compute_subnetwork" "starmap_subnetwork" {
  description   = "Subnetwork for StarMap cluster ${var.cluster_name}"
  ip_cidr_range = "10.0.0.0/22"
  name          = "${google_compute_network.starmap_network.name}-subnet"
  network       = google_compute_network.starmap_network.self_link
  purpose       = "PRIVATE"
}
