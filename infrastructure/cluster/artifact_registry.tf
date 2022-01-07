resource "google_artifact_registry_repository" "starmap" {
  provider = google-beta

  location      = "us-central1"
  repository_id = "starmap"
  description   = "StarMap pipeline images"
  format        = "DOCKER"
}

resource "google_artifact_registry_repository_iam_binding" "starmap_admin" {
  provider = google-beta

  project    = google_artifact_registry_repository.starmap.project
  location   = google_artifact_registry_repository.starmap.location
  repository = google_artifact_registry_repository.starmap.name
  role       = "roles/artifactregistry.repoAdmin"
  members    = [for u in var.admin_users : "user:${u}"]
}

resource "google_artifact_registry_repository_iam_binding" "starmap_allowed" {
  provider = google-beta

  project    = google_artifact_registry_repository.starmap.project
  location   = google_artifact_registry_repository.starmap.location
  repository = google_artifact_registry_repository.starmap.name
  role       = "roles/artifactregistry.reader"
  members    = [for u in var.allowed_users : "user:${u}"]
}
