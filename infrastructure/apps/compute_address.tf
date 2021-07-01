resource "google_compute_global_address" "frontend" {
  description = "Data Portal"
  name        = "frontend-${local.cluster_name}"
}

resource "google_compute_address" "jhub" {
  description = "JupyterHub"
  name        = "jhub-${local.cluster_name}"
}
