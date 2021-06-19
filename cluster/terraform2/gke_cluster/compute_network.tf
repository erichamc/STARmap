resource "google_compute_network" "starmap_network" {
  description = "Private network for the cluster"
  name        = var.cluster_name
}
