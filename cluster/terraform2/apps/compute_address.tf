resource "google_compute_address" "frontend" {
  address_type = "EXTERNAL"
  description  = "Data Portal"
  name         = "frontend-${local.cluster_name}"
  network_tier = "PREMIUM"
}

resource "google_compute_address" "jhub" {
  address_type = "EXTERNAL"
  description  = "JupyterHub"
  name         = "jhub-${local.cluster_name}"
  network_tier = "PREMIUM"
}
