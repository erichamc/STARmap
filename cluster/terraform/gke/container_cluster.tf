resource "google_container_cluster" "tfer--starmap-002D-prod-002D-20201008" {
  addons_config {
    network_policy_config {
      disabled = "true"
    }
  }

  cluster_autoscaling {
    enabled = "false"
  }

  cluster_ipv4_cidr = "10.4.0.0/14"

  database_encryption {
    state = "DECRYPTED"
  }

  default_max_pods_per_node   = "110"
  enable_binary_authorization = "false"
  enable_intranode_visibility = "false"
  enable_kubernetes_alpha     = "false"
  enable_legacy_abac          = "false"
  enable_shielded_nodes       = "false"
  enable_tpu                  = "false"
  initial_node_count          = "0"

  ip_allocation_policy {
    cluster_ipv4_cidr_block  = "10.4.0.0/14"
    services_ipv4_cidr_block = "10.0.16.0/20"
  }

  location        = "us-central1-f"
  logging_service = "logging.googleapis.com/kubernetes"

  master_auth {
    client_certificate_config {
      issue_client_certificate = "false"
    }
  }

  monitoring_service = "monitoring.googleapis.com/kubernetes"
  name               = "starmap-prod-20201008"
  network            = "projects/starmap-251322/global/networks/default"

  network_policy {
    enabled  = "false"
    provider = "PROVIDER_UNSPECIFIED"
  }

  networking_mode = "VPC_NATIVE"
  node_locations  = ["us-central1-a", "us-central1-b"]
  node_version    = "1.19.9-gke.1400"
  project         = "starmap-251322"

  release_channel {
    channel = "REGULAR"
  }

  subnetwork = "projects/starmap-251322/regions/us-central1/subnetworks/gke-starmap-prod-20201008-subnet-b62934de"
}
