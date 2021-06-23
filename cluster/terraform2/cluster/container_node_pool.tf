resource "google_container_node_pool" "manager" {
  name               = "manager"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "1"

  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "20"
    min_node_count = "1"
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "worker4" {
  name               = "worker4"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-4"
    disk_type    = "pd-ssd"
    disk_size_gb = "100"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-preemptible"
      value  = "true"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "worker4_gpu" {
  name               = "worker4-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_zones
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-4"
    disk_type    = "pd-ssd"
    disk_size_gb = "100"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-preemptible"
      value  = "true"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "worker8" {
  name               = "worker8"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-8"
    disk_type    = "pd-ssd"
    disk_size_gb = "100"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-preemptible"
      value  = "true"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "400"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "worker8_gpu" {
  name               = "worker8-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_zones
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-8"
    disk_type    = "pd-ssd"
    disk_size_gb = "100"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-preemptible"
      value  = "true"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    min_node_count = "0"
    max_node_count = "400"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "worker16" {
  name               = "worker16"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-16"
    disk_type    = "pd-ssd"
    disk_size_gb = "100"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-preemptible"
      value  = "true"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    min_node_count = "0"
    max_node_count = "400"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "worker16_gpu_bigdisk" {
  name               = "worker16-gpu-bigdisk"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_zones
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-16"
    disk_type    = "pd-ssd"
    disk_size_gb = "5000"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-preemptible"
      value  = "true"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "nvidia.com/gpu"
      value  = "present"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "starmap.org/bigdisk"
      value  = "true"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "20"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "jhub4" {
  name               = "jhub4"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "jhub32" {
  name               = "jhub32"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-32"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    labels = {
      "hub.jupyter.org/node-purpose" = "user"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "hub.jupyter.org/dedicated"
      value  = "user"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

resource "google_container_node_pool" "jhub32_gpu" {
  name               = "jhub32-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-32"
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    guest_accelerator {
      count = "2"
      type  = "nvidia-tesla-t4"
    }
    labels = {
      "hub.jupyter.org/node-purpose" = "user"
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
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = "5"
    min_node_count = "0"
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}
