resource "google_compute_address" "frontend" {
  address_type = "EXTERNAL"
  description  = "Data Portal"
  name         = "${var.cluster_name}-frontend"
  network_tier = "PREMIUM"
  region       = var.cluster_region
}

resource "google_compute_address" "jhub" {
  address_type = "EXTERNAL"
  description  = "JupyterHub"
  name         = "${var.cluster_name}-jhub"
  network_tier = "PREMIUM"
  region       = var.cluster_region
}

resource "google_compute_address" "viewer" {
  address_type = "EXTERNAL"
  description  = "Data Viewer"
  name         = "${var.cluster_name}-viewer"
  network_tier = "PREMIUM"
  region       = var.cluster_region
}
