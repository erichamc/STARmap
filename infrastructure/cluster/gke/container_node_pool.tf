resource "google_container_node_pool" "manager" {
  name               = "manager"
  cluster            = google_container_cluster.starmap_cluster.name
  location           = var.cluster_region
  node_locations     = [var.cluster_zone]
  initial_node_count = 1

  node_config {
    machine_type = "n1-highmem-8"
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
    max_node_count = 30
    min_node_count = 1
  }

  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

locals {
  worker_config = {
    "worker2" : { "machine_type" : "n2-highmem-2", "gpu" : 0 },
    "worker16" : { "machine_type" : "n2d-highmem-16", "gpu" : 0, "disk_size_gb": 512},
    "worker4-gpu" : { "machine_type" : "n1-highmem-4", "gpu" : 1 },
    "worker8-gpu" : { "machine_type" : "n1-highmem-8", "gpu" : 1 },
    "worker16-gpu" : { "machine_type" : "n1-highmem-16", "gpu" : 1},
    "segment-gpu" : { "machine_type" : "n1-highmem-16", "gpu" : 1 },
    "igneous" : { "machine_type" : "n1-highmem-8", "gpu" : 0 },
    "stitcher" : { "machine_type" : "n1-highmem-16", "gpu" : 1, "disk_size_gb" : 5000 },
  }
}
resource "google_container_node_pool" "worker" {
  provider = google-beta
  for_each = local.worker_config

  name               = each.key
  cluster            = google_container_cluster.starmap_cluster.name
  location           = var.cluster_region
  node_locations     = each.value.gpu > 0 ? var.gpu_node_zones : [var.cluster_zone]
  initial_node_count = 0
  node_config {
    machine_type = each.value.machine_type
    disk_type    = "pd-ssd"
    disk_size_gb = lookup(each.value, "disk_size_gb", 100)
    image_type   = "COS"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]

    spot = "true"
    taint {
      effect = "NO_SCHEDULE"
      key    = "cloud.google.com/gke-spot"
      value  = "true"
    }

    labels = {
      "starmap.org/node-purpose" = each.key
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "starmap.org/dedicated"
      value  = each.key
    }

    guest_accelerator {
      count = each.value.gpu
      type  = "nvidia-tesla-t4"
    }

    dynamic "taint" {
      for_each = each.value.gpu > 0 ? [0] : []
      content {
        effect = "NO_SCHEDULE"
        key    = "nvidia.com/gpu"
        value  = "present"
      }
    }

    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = 1000
    min_node_count = 0
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}

locals {
  jhub_config = {
    "jhub4" : { "machine_type" : "n1-highmem-8", "gpu" : false }
    "jhub32" : { "machine_type" : "n1-highmem-32", "gpu" : false }
    "jhub32-gpu" : { "machine_type" : "n1-highmem-32", "gpu" : true}
  }
}
resource "google_container_node_pool" "jhub" {
  for_each = local.jhub_config

  name               = each.key
  cluster            = google_container_cluster.starmap_cluster.name
  location           = var.cluster_region
  node_locations     = each.value.gpu ? var.gpu_node_zones : [var.cluster_zone]
  initial_node_count = 0
  node_config {
    machine_type = each.value.machine_type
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
    dynamic "guest_accelerator" {
      for_each = each.value.gpu ? [0] : []
      content {
        count = 2
        type  = "nvidia-tesla-t4"
      }
    }
    dynamic "taint" {
      for_each = each.value.gpu ? [0] : []
      content {
        effect = "NO_SCHEDULE"
        key    = "nvidia.com/gpu"
        value  = "present"
      }
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }
  autoscaling {
    max_node_count = 5
    min_node_count = 0
  }
  lifecycle {
    ignore_changes = [
      node_count
    ]
  }
}
