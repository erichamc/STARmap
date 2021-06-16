resource "google_container_node_pool" "manager" {
  name               = "manager"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "1"

  node_config {
    machine_type = "n1-highmem-4"
    disk_type    = "pd-standard"
    disk_size_gb = "50"
    image_type   = "COS_CONTAINERD"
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

resource "google_container_node_pool" "worker_small" {
  name               = "worker-small"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = [
      "https://www.googleapis.com/auth/devstorage.read_write",
      "https://www.googleapis.com/auth/logging.write",
      "https://www.googleapis.com/auth/monitoring"
    ]
    preemptible = "true"
    taint {
      effect = "NO_SCHEDULE"
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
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

resource "google_container_node_pool" "worker_small_gpu" {
  name               = "worker-small-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_zones
  initial_node_count = "0"
  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-standard"
    disk_size_gb = "100"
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
      key    = "k8s.dask.org/dedicated"
      value  = "worker"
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

# resource "google_container_node_pool" "worker_large" {
#   name               = "worker-large"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-8"
#     image_type   = "COS"
#     disk_size_gb = "200"
#     disk_type    = "pd-ssd"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     preemptible = "true"
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "k8s.dask.org/dedicated"
#       value  = "worker"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "400"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "worker_large_gpu" {
#   name               = "worker-large-gpu"
#   cluster            = google_container_cluster.starmap_cluster.name
#   node_locations     = var.gpu_node_zones
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-8"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-standard"
#     disk_size_gb = "100"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     preemptible = "true"
#     guest_accelerator {
#       count = "1"
#       type  = "nvidia-tesla-t4"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "k8s.dask.org/dedicated"
#       value  = "worker"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "nvidia.com/gpu"
#       value  = "present"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "400"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "worker_stitch" {
#   name               = "worker-stitch"
#   cluster            = google_container_cluster.starmap_cluster.name
#   node_locations     = var.gpu_node_zones
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-16"
#     image_type   = "COS_CONTAINERD"
#     disk_size_gb = "5000"
#     disk_type    = "pd-standard"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     preemptible = "true"
#     guest_accelerator {
#       count = "1"
#       type  = "nvidia-tesla-t4"
#     }
#     labels = {
#       "starmap.org/node-purpose" = "stitcher"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "k8s.dask.org/dedicated"
#       value  = "worker"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "starmap.org/role"
#       value  = "stitcher"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "nvidia.com/gpu"
#       value  = "present"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "20"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "igneous" {
#   name               = "igneous"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "1"
#   node_config {
#     machine_type = "n1-standard-16"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-standard"
#     disk_size_gb = "10"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     preemptible = "true"
#     labels = {
#       "starmap.org/node-purpose" = "igneous"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "starmap.org/role"
#       value  = "igneous"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     min_node_count = "1"
#     max_node_count = "400"
#   }
# }

# resource "google_container_node_pool" "jhub_small" {
#   name               = "jhub-small"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-4"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-ssd"
#     disk_size_gb = "200"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     labels = {
#       "hub.jupyter.org/node-purpose" = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "hub.jupyter.org/dedicated"
#       value  = "user"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "5"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "jhub_large" {
#   name               = "jhub-large"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-32"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-ssd"
#     disk_size_gb = "200"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     labels = {
#       "hub.jupyter.org/node-purpose" = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "hub.jupyter.org/dedicated"
#       value  = "user"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "5"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "jhub_large_gpu" {
#   name               = "jhub-large-gpu"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-32"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-ssd"
#     disk_size_gb = "200"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     guest_accelerator {
#       count = "2"
#       type  = "nvidia-tesla-t4"
#     }
#     labels = {
#       "hub.jupyter.org/node-purpose" = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "hub.jupyter.org/dedicated"
#       value  = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "nvidia.com/gpu"
#       value  = "present"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "5"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "jhub_xlarge" {
#   name               = "jhub-xlarge"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-96"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-ssd"
#     disk_size_gb = "200"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     labels = {
#       "hub.jupyter.org/node-purpose" = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "hub.jupyter.org/dedicated"
#       value  = "user"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "5"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }

# resource "google_container_node_pool" "jhub_xlarge_gpu" {
#   name               = "jhub-xlarge-gpu"
#   cluster            = google_container_cluster.starmap_cluster.name
#   initial_node_count = "0"
#   node_config {
#     machine_type = "n1-highmem-96"
#     image_type   = "COS_CONTAINERD"
#     disk_type    = "pd-ssd"
#     disk_size_gb = "200"
#     oauth_scopes = [
#       "https://www.googleapis.com/auth/devstorage.read_write",
#       "https://www.googleapis.com/auth/logging.write",
#       "https://www.googleapis.com/auth/monitoring"
#     ]
#     guest_accelerator {
#       count = "4"
#       type  = "nvidia-tesla-t4"
#     }
#     labels = {
#       "hub.jupyter.org/node-purpose" = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "hub.jupyter.org/dedicated"
#       value  = "user"
#     }
#     taint {
#       effect = "NO_SCHEDULE"
#       key    = "nvidia.com/gpu"
#       value  = "present"
#     }
#     metadata = {
#       disable-legacy-endpoints = "true"
#     }
#   }
#   autoscaling {
#     max_node_count = "5"
#     min_node_count = "0"
#   }
#   lifecycle {
#     ignore_changes = [
#       node_count
#     ]
#   }
# }
