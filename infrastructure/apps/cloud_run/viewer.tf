data "google_compute_default_service_account" "default" {
}

resource "google_cloud_run_service" "viewer" {
  name     = "viewer-${var.cluster_name}"
  location = var.cluster_region

  template {
    spec {
      service_account_name = data.google_compute_default_service_account.default.email
      containers {
        image = "us-central1-docker.pkg.dev/starmap-251322/starmap/starmap_viewer:${var.starmap_image_tag}"
        ports {
          name           = "http1"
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
  name     = var.dns_viewer
  location = google_cloud_run_service.viewer.location

  metadata {
    # This namespace must be the project name.
    namespace = var.project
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
