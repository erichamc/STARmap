resource "google_compute_global_address" "tfer--google-002D-managed-002D-services-002D-default" {
  address       = "10.122.144.0"
  address_type  = "INTERNAL"
  description   = "IP Range for peer networks."
  name          = "google-managed-services-default"
  network       = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  prefix_length = "20"
  project       = "starmap-251322"
  purpose       = "VPC_PEERING"
}
