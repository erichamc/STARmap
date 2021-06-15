resource "google_compute_network" "starmap_network" {
  description = "Default network for the project"
  name        = var.cluster_name
}
