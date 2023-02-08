resource "google_container_cluster" "starmap_cluster" {
  name            = var.cluster_name
  location        = var.cluster_region
  node_locations  = [var.cluster_zone]
  networking_mode = "VPC_NATIVE"
  network         = var.network_id
  subnetwork      = var.subnetwork_id
  # IP Allocation Policy required for VPC_NATIVE cluster.
  ip_allocation_policy {}

  # Move to v1.22 and delete node termination handler once dask-gateway can support v1.22.
  # https://issuetracker.google.com/issues/204415098
  min_master_version = "1.21.14-gke.14600"
  release_channel {
    channel = "REGULAR"
  }

  # We can't create a cluster with no node pool defined, but we want to only use
  # separately managed node pools. So we create the smallest possible default
  # node pool and immediately delete it.
  remove_default_node_pool = true
  initial_node_count       = 1
}
