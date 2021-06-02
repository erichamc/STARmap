resource "google_storage_bucket" "tfer--artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket_policy_only          = "false"
  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US"
  name                        = "artifacts.starmap-251322.appspot.com"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--datajoint" {
  bucket_policy_only          = "false"
  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US"
  name                        = "datajoint"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--gcf-002D-sources-002D-580111596307-002D-us-002D-central1" {
  bucket_policy_only = "false"

  cors {
    max_age_seconds = "0"
    method          = ["GET"]
    origin          = ["https://*.cloud.google.com", "https://*.corp.google.com", "https://*.corp.google.com:*"]
  }

  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US-CENTRAL1"
  name                        = "gcf-sources-580111596307-us-central1"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--staging-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket_policy_only       = "false"
  default_event_based_hold = "false"
  force_destroy            = "false"

  lifecycle_rule {
    action {
      type = "Delete"
    }

    condition {
      age                        = "15"
      created_before             = ""
      days_since_custom_time     = "0"
      days_since_noncurrent_time = "0"
      num_newer_versions         = "0"
      with_state                 = "ANY"
    }
  }

  location                    = "US"
  name                        = "staging.starmap-251322.appspot.com"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--starmap-002D-251322-002E-appspot-002E-com" {
  bucket_policy_only          = "false"
  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US"
  name                        = "starmap-251322.appspot.com"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--starmap-002D-archive" {
  bucket_policy_only          = "false"
  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US-CENTRAL1"
  name                        = "starmap-archive"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "ARCHIVE"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--starmap-002D-dev" {
  bucket_policy_only = "false"

  cors {
    max_age_seconds = "3600"
    method          = ["GET", "HEAD"]
    origin          = ["http://localhost:80", "http://localhost:8080", "http://localhost:8081", "http://localhost:8082", "http://localhost:8888", "http://localhost:8889", "https://neuroglancer-demo.appspot.com", "http://35.188.6.163/", "https://35.188.6.163/"]
    response_header = ["Content-Type"]
  }

  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US-CENTRAL1"
  name                        = "starmap-dev"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--starmap-002D-processing" {
  bucket_policy_only = "false"

  cors {
    max_age_seconds = "3600"
    method          = ["GET", "HEAD"]
    origin          = ["http://localhost:80", "http://localhost:8080", "http://localhost:8081", "http://localhost:8082", "http://localhost:8888", "http://localhost:8889", "https://neuroglancer-demo.appspot.com", "http://35.188.6.163/", "https://35.188.6.163/"]
    response_header = ["Content-Type"]
  }

  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US-CENTRAL1"
  name                        = "starmap-processing"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--starmap-002D-prod" {
  bucket_policy_only          = "false"
  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US-CENTRAL1"
  name                        = "starmap-prod"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}

resource "google_storage_bucket" "tfer--starmap-002D-viewer" {
  bucket_policy_only = "true"

  cors {
    max_age_seconds = "3600"
    method          = ["GET", "HEAD"]
    origin          = ["http://localhost:80", "http://localhost:8080", "http://localhost:8081", "http://localhost:8082", "http://localhost:8888", "http://localhost:8889", "https://neuroglancer-demo.appspot.com", "http://viewer.starmap.dlab.science", "https://starmap-251322.appspot.com", "http://starmap-251322.appspot.com"]
    response_header = ["Content-Type"]
  }

  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US-CENTRAL1"
  name                        = "starmap-viewer"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "true"
}

resource "google_storage_bucket" "tfer--us-002E-artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket_policy_only          = "false"
  default_event_based_hold    = "false"
  force_destroy               = "false"
  location                    = "US"
  name                        = "us.artifacts.starmap-251322.appspot.com"
  project                     = "starmap-251322"
  requester_pays              = "false"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = "false"
}
