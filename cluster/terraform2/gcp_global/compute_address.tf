resource "google_compute_address" "frontend" {
  address      = "34.70.1.82"
  address_type = "EXTERNAL"
  description  = "Data Portal"
  name         = "frontend"
  network_tier = "PREMIUM"
}

resource "google_compute_address" "jhub" {
  address      = "35.224.124.93"
  address_type = "EXTERNAL"
  description  = "JupyterHub"
  name         = "jhub"
  network_tier = "PREMIUM"
}
