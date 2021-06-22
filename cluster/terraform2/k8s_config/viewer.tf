resource "google_cloud_run_service" "viewer" {
  name     = "viewer-${data.terraform_remote_state.gke_cluster.outputs.cluster_name}"
  location = data.terraform_remote_state.gke_cluster.outputs.cluster_region

  template {
    spec {
      containers {
        image = "gcr.io/starmap-251322/starmap_viewer:${var.starmap_image_tag}"
        ports {
          container_port = 80
        }
      }
    }
  }
  traffic {
    percent         = 100
    latest_revision = true
  }
}

resource "google_cloud_run_domain_mapping" "viewer" {
  location = google_cloud_run_service.viewer.location
  name     = data.terraform_remote_state.gke_cluster.outputs.google_dns_record_set_viewer_name

  metadata {
    # This namespace must be the project name.
    namespace = data.terraform_remote_state.gke_cluster.outputs.project
  }

  spec {
    route_name = google_cloud_run_service.viewer.name
  }
}

data "google_iam_policy" "noauth" {
  binding {
    role = "roles/run.invoker"
    members = [
      "allUsers",
    ]
  }
}

resource "google_cloud_run_service_iam_policy" "noauth" {
  location = google_cloud_run_service.viewer.location
  project  = google_cloud_run_service.viewer.project
  service  = google_cloud_run_service.viewer.name

  policy_data = data.google_iam_policy.noauth.policy_data
}
