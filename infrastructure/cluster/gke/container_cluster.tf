resource "google_container_cluster" "starmap_cluster" {
  name            = var.cluster_name
  location        = var.cluster_region
  node_locations  = [var.cluster_zone]
  networking_mode = "VPC_NATIVE"
  network         = google_compute_network.starmap_network.self_link
  subnetwork      = google_compute_subnetwork.starmap_subnetwork.self_link
  # IP Allocation Policy required for VPC_NATIVE cluster.
  ip_allocation_policy {}

  min_master_version = "1.21.3-gke.900"

  release_channel {
    channel = "RAPID"
  }

  # We can't create a cluster with no node pool defined, but we want to only use
  # separately managed node pools. So we create the smallest possible default
  # node pool and immediately delete it.
  remove_default_node_pool = true
  initial_node_count       = 1
}
