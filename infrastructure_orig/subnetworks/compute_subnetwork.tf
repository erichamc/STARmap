resource "google_compute_subnetwork" "tfer--default" {
  ip_cidr_range = "10.128.0.0/20"

  log_config {
    aggregation_interval = "INTERVAL_15_MIN"
    filter_expr          = "true"
    flow_sampling        = "1"
    metadata             = "INCLUDE_ALL_METADATA"
  }

  name                       = "default"
  network                    = data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link
  private_ip_google_access   = "false"
  private_ipv6_google_access = "DISABLE_GOOGLE_ACCESS"
  project                    = "starmap-251322"
  region                     = "us-central1"
}

resource "google_compute_subnetwork" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-subnet-002D-b62934de" {
  description                = "auto-created subnetwork for cluster \"starmap-prod-20201008\""
  ip_cidr_range              = "10.0.0.0/22"
  name                       = "gke-starmap-prod-20201008-subnet-b62934de"
  network                    = data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link
  private_ip_google_access   = "false"
  private_ipv6_google_access = "DISABLE_GOOGLE_ACCESS"
  project                    = "starmap-251322"
  region                     = "us-central1"

  secondary_ip_range {
    ip_cidr_range = "10.4.0.0/14"
    range_name    = "gke-starmap-prod-20201008-pods-b62934de"
  }

  secondary_ip_range {
    ip_cidr_range = "10.0.16.0/20"
    range_name    = "gke-starmap-prod-20201008-services-b62934de"
  }
}
