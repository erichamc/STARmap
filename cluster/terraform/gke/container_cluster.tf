resource "google_container_cluster" "starmap_cluster" {
  name            = var.cluster_name
  location        = var.cluster_location
  node_locations  = var.node_locations
  networking_mode = "VPC_NATIVE"
  release_channel {
    channel = "REGULAR"
  }
  # The following are the current values that were automatically generated.  It is unknown if these can be removed.
  network    = "projects/starmap-251322/global/networks/default"
  subnetwork = "projects/starmap-251322/regions/us-central1/subnetworks/gke-starmap-prod-20201008-subnet-b62934de"
}
