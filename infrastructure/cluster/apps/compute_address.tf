resource "google_compute_global_address" "frontend" {
  description = "Data Portal"
  name        = "frontend-${var.cluster_name}"
}

resource "google_compute_address" "jhub" {
  description = "JupyterHub"
  name        = "jhub-${var.cluster_name}"
}
