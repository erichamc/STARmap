# This file contains older, legacy setup that will be removed.
variable "cluster_region" {
  type    = string
  default = "us-central1"
}

variable "starmap_image_tag" {
  type    = string
  default = "2021.6.25"
}

resource "google_dns_record_set" "viewer" {
  managed_zone = google_dns_managed_zone.dns_zone.name
  name         = "viewer.starmap.${google_dns_managed_zone.dns_zone.dns_name}"
  type         = "CNAME"
  rrdatas      = ["ghs.googlehosted.com."]
  ttl          = 300
}

resource "google_dns_record_set" "jhub" {
  managed_zone = google_dns_managed_zone.dns_zone.name
  name         = "jhub.starmap.${google_dns_managed_zone.dns_zone.dns_name}"
  type         = "A"
  rrdatas      = ["35.224.124.93"]
  ttl          = 300
}

resource "google_dns_record_set" "frontend" {
  managed_zone = google_dns_managed_zone.dns_zone.name
  name         = "starmap.${google_dns_managed_zone.dns_zone.dns_name}"
  type         = "A"
  rrdatas      = ["34.70.1.82"]
  ttl          = 300
}

resource "google_cloud_run_service" "viewer" {
  name     = "viewer"
  location = var.cluster_region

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
  name     = trimsuffix(google_dns_record_set.viewer.name, ".")

  metadata {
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
