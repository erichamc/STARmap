resource "google_container_cluster" "starmap_cluster" {
  name     = var.cluster_name
  location = var.cluster_zone

  networking_mode = "VPC_NATIVE"

  # IP Allocation Policy required for VPC_NATIVE cluster.
  ip_allocation_policy {}

  release_channel {
    channel = "STABLE"
  }

  # We can't create a cluster with no node pool defined, but we want to only use
  # separately managed node pools. So we create the smallest possible default
  # node pool and immediately delete it.
  remove_default_node_pool = true
  initial_node_count       = 1
}
