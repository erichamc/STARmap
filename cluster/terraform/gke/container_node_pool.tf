resource "google_container_node_pool" "igneous" {
  autoscaling {
    max_node_count = "400"
    min_node_count = "1"
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "1"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "igneous"

  node_config {
    disk_size_gb = "10"
    disk_type    = "pd-standard"
    image_type   = "COS_CONTAINERD"

    labels = {
      "starmap.org/node-purpose" = "igneous"
    }

    local_ssd_count = "0"
    machine_type    = "n1-standard-16"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/compute", "https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/service.management.readonly", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/taskqueue", "https://www.googleapis.com/auth/cloud-platform", "https://www.googleapis.com/auth/servicecontrol", "https://www.googleapis.com/auth/trace.append"]
    preemptible     = "true"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "starmap.org/role"
      value  = "igneous"
    }
  }

  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_jhub-002D-user-002D-pool-002D-large" {
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "1"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "jhub-user-pool-large"

  node_config {
    disk_size_gb = "200"
    disk_type    = "pd-ssd"
    image_type   = "COS_CONTAINERD"

    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }

    local_ssd_count = "0"
    machine_type    = "n1-highmem-32"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]
    preemptible     = "false"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }
  }

  node_count     = "0"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_jhub-002D-user-002D-pool-002D-large-002D-gpu" {
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "0"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "jhub-user-pool-large-gpu"

  node_config {
    disk_size_gb = "200"
    disk_type    = "pd-ssd"

    guest_accelerator {
      count = "2"
      type  = "nvidia-tesla-t4"
    }

    image_type = "COS_CONTAINERD"

    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }

    local_ssd_count = "0"
    machine_type    = "n1-highmem-32"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write"]
    preemptible     = "false"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
  }

  node_count     = "0"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_jhub-002D-user-002D-pool-002D-small" {
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "1"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "jhub-user-pool-small"

  node_config {
    disk_size_gb = "200"
    disk_type    = "pd-ssd"
    image_type   = "COS_CONTAINERD"

    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }

    local_ssd_count = "0"
    machine_type    = "n1-highmem-4"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/monitoring"]
    preemptible     = "false"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }
  }

  node_count     = "0"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_jhub-002D-user-002D-pool-002D-xlarge" {
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "1"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "jhub-user-pool-xlarge"

  node_config {
    disk_size_gb = "200"
    disk_type    = "pd-ssd"
    image_type   = "COS_CONTAINERD"

    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }

    local_ssd_count = "0"
    machine_type    = "n1-highmem-96"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]
    preemptible     = "false"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }
  }

  node_count     = "0"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_jhub-002D-user-002D-pool-002D-xlarge-002D-gpu" {
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "0"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "jhub-user-pool-xlarge-gpu"

  node_config {
    disk_size_gb = "200"
    disk_type    = "pd-ssd"

    guest_accelerator {
      count = "4"
      type  = "nvidia-tesla-t4"
    }

    image_type = "COS_CONTAINERD"

    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }

    local_ssd_count = "0"
    machine_type    = "n1-highmem-96"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/devstorage.full_control"]
    preemptible     = "false"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
  }

  node_count     = "0"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_manager-002D-pool" {
  autoscaling {
    max_node_count = "20"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "7"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "manager-pool"

  node_config {
    disk_size_gb    = "50"
    disk_type       = "pd-standard"
    image_type      = "COS_CONTAINERD"
    local_ssd_count = "0"
    machine_type    = "n1-highmem-4"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]
    preemptible     = "false"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }
  }

  node_count     = "1"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_wrkr-002D-cpu-002D-sm2" {
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "0"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "wrkr-cpu-sm2"

  node_config {
    disk_size_gb    = "200"
    disk_type       = "pd-ssd"
    image_type      = "COS"
    local_ssd_count = "0"
    machine_type    = "n1-highmem-4"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible     = "true"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
    }
  }

  node_count     = "21"
  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "wrkr-cpu" {
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "0"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "wrkr-cpu"

  node_config {
    disk_size_gb    = "200"
    disk_type       = "pd-ssd"
    image_type      = "COS"
    local_ssd_count = "0"
    machine_type    = "n1-highmem-8"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible     = "true"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
    }
  }

  node_locations = ["us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_wrkr-002D-gpu" {
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "0"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "wrkr-gpu"

  node_config {
    disk_size_gb = "100"
    disk_type    = "pd-standard"

    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }

    image_type      = "COS_CONTAINERD"
    local_ssd_count = "0"
    machine_type    = "n1-highmem-4"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible     = "true"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
  }

  node_count     = "9"
  node_locations = ["us-central1-b", "us-central1-a", "us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_wrkr-002D-gpu-002D-big" {
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "10"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "wrkr-gpu-big"

  node_config {
    disk_size_gb = "100"
    disk_type    = "pd-standard"

    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }

    image_type      = "COS_CONTAINERD"
    local_ssd_count = "0"
    machine_type    = "n1-highmem-8"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible     = "true"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
  }

  node_count     = "28"
  node_locations = ["us-central1-b", "us-central1-f", "us-central1-a"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}

resource "google_container_node_pool" "tfer--starmap-002D-prod-002D-20201008_wrkr-002D-stitch" {
  autoscaling {
    max_node_count = "20"
    min_node_count = "0"
  }


  lifecycle {
    ignore_changes = [
      node_count
    ]
  }

  cluster            = google_container_cluster.tfer--starmap-002D-prod-002D-20201008.name
  initial_node_count = "0"
  location           = "us-central1-f"

  management {
    auto_repair  = "true"
    auto_upgrade = "true"
  }

  max_pods_per_node = "110"
  name              = "wrkr-stitch"

  node_config {
    disk_size_gb = "5000"
    disk_type    = "pd-standard"

    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }

    image_type = "COS_CONTAINERD"

    labels = {
      "starmap.org/node-purpose" = "stitcher"
    }

    local_ssd_count = "0"
    machine_type    = "n1-highmem-16"

    metadata = {
      disable-legacy-endpoints = "true"
    }

    oauth_scopes    = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]
    preemptible     = "true"
    service_account = "default"

    shielded_instance_config {
      enable_integrity_monitoring = "true"
      enable_secure_boot          = "false"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "starmap.org/role"
      value  = "stitcher"
    }

    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
  }

  node_count     = "2"
  node_locations = ["us-central1-b", "us-central1-a", "us-central1-f"]
  project        = "starmap-251322"

  upgrade_settings {
    max_surge       = "1"
    max_unavailable = "0"
  }

  version = "1.19.9-gke.1400"
}
