resource "google_compute_address" "tfer--frontend" {
  address      = "34.70.1.82"
  address_type = "EXTERNAL"
  description  = "Data Portal"
  name         = "frontend"
  network_tier = "PREMIUM"
  project      = "starmap-251322"
  region       = "us-central1"
}

resource "google_compute_address" "tfer--jhub" {
  address      = "35.224.124.93"
  address_type = "EXTERNAL"
  description  = "JupyterHub"
  name         = "jhub"
  network_tier = "PREMIUM"
  project      = "starmap-251322"
  region       = "us-central1"
}

resource "google_compute_address" "tfer--viewer" {
  address      = "35.232.78.237"
  address_type = "EXTERNAL"
  description  = "Neuroglancer"
  name         = "viewer"
  network_tier = "PREMIUM"
  project      = "starmap-251322"
  region       = "us-central1"
}
