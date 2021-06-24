resource "google_container_node_pool" "igneous" {
  name               = "igneous"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "1"

  node_config {
    machine_type = "n1-standard-16"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-standard"
    disk_size_gb = "10"
    oauth_scopes = ["https://www.googleapis.com/auth/compute", "https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/service.management.readonly", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/taskqueue", "https://www.googleapis.com/auth/cloud-platform", "https://www.googleapis.com/auth/servicecontrol", "https://www.googleapis.com/auth/trace.append"]
    preemptible  = "true"
    labels = {
      "starmap.org/node-purpose" = "igneous"
    }
    taint {
      effect = "NO_SCHEDULE"
      key    = "starmap.org/role"
      value  = "igneous"
    }
    metadata = {
      disable-legacy-endpoints = "true"
    }
  }

  autoscaling {
    min_node_count = "1"
    max_node_count = "400"
  }
}

resource "google_container_node_pool" "starmap_cluster_jhub_large" {
  name               = "jhub-user-pool-large"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-32"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]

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

resource "google_container_node_pool" "starmap_cluster_jhub_large_gpu" {
  name               = "jhub-user-pool-large-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-32"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = ["https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write"]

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

resource "google_container_node_pool" "starmap_cluster_jhub_sm" {
  name               = "jhub-user-pool-small"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/monitoring"]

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

resource "google_container_node_pool" "starmap_cluster_jhub_xlarge" {
  name               = "jhub-user-pool-xlarge"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-96"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]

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

resource "google_container_node_pool" "starmap_cluster_jhub_xlarge_gpu" {
  name               = "jhub-user-pool-xlarge-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-96"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = ["https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/devstorage.full_control"]

    guest_accelerator {
      count = "4"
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

resource "google_container_node_pool" "starmap_cluster_manager" {
  name               = "manager-pool"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    disk_size_gb = "50"
    disk_type    = "pd-standard"
    image_type   = "COS_CONTAINERD"
    machine_type = "n1-highmem-4"

    oauth_scopes = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]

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

resource "google_container_node_pool" "starmap_cluster_worker_sm" {
  name               = "wrkr-cpu-sm2"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS"
    disk_type    = "pd-ssd"
    disk_size_gb = "200"
    oauth_scopes = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible  = "true"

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

resource "google_container_node_pool" "wrkr-cpu" {
  name               = "wrkr-cpu"
  cluster            = google_container_cluster.starmap_cluster.name
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-8"
    image_type   = "COS"
    disk_size_gb = "200"
    disk_type    = "pd-ssd"
    oauth_scopes = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible  = "true"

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

resource "google_container_node_pool" "starmap_cluster_worker_gpu" {
  name               = "wrkr-gpu"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_locations
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-4"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-standard"
    disk_size_gb = "100"
    oauth_scopes = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible  = "true"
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

resource "google_container_node_pool" "starmap_cluster_worker_gpu_big" {
  name               = "wrkr-gpu-big"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_locations
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-8"
    image_type   = "COS_CONTAINERD"
    disk_type    = "pd-standard"
    disk_size_gb = "100"
    oauth_scopes = ["https://www.googleapis.com/auth/devstorage.full_control", "https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring"]
    preemptible  = "true"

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

resource "google_container_node_pool" "starmap_cluster_wrkr-stitch" {
  name               = "wrkr-stitch"
  cluster            = google_container_cluster.starmap_cluster.name
  node_locations     = var.gpu_node_locations
  initial_node_count = "0"

  node_config {
    machine_type = "n1-highmem-16"
    image_type   = "COS_CONTAINERD"
    disk_size_gb = "5000"
    disk_type    = "pd-standard"
    oauth_scopes = ["https://www.googleapis.com/auth/logging.write", "https://www.googleapis.com/auth/monitoring", "https://www.googleapis.com/auth/devstorage.full_control"]
    preemptible  = "true"

    guest_accelerator {
      count = "1"
      type  = "nvidia-tesla-t4"
    }

    labels = {
      "starmap.org/node-purpose" = "stitcher"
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
