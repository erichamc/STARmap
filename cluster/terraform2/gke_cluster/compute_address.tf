resource "google_compute_address" "frontend" {
  address_type = "EXTERNAL"
  description  = "Data Portal"
  name         = "frontend-${var.cluster_name}"
  network_tier = "PREMIUM"
}

resource "google_compute_address" "jhub" {
  address_type = "EXTERNAL"
  description  = "JupyterHub"
  name         = "jhub-${var.cluster_name}"
  network_tier = "PREMIUM"
}
