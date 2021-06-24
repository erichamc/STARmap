resource "google_cloud_run_service" "viewer" {
  name     = "viewer-${local.cluster_name}"
  location = local.cluster_region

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
  name     = trimsuffix(google_dns_record_set.viewer.name, ".")
  location = google_cloud_run_service.viewer.location

  metadata {
    # This namespace must be the project name.
    namespace = data.google_container_cluster.gke_cluster.project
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
