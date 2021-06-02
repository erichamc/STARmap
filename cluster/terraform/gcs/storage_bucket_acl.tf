resource "google_storage_bucket_acl" "tfer--artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "artifacts.starmap-251322.appspot.com"
}

resource "google_storage_bucket_acl" "tfer--datajoint" {
  bucket = "datajoint"
}

resource "google_storage_bucket_acl" "tfer--gcf-002D-sources-002D-580111596307-002D-us-002D-central1" {
  bucket = "gcf-sources-580111596307-us-central1"
}

resource "google_storage_bucket_acl" "tfer--staging-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "staging.starmap-251322.appspot.com"
}

resource "google_storage_bucket_acl" "tfer--starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "starmap-251322.appspot.com"
}

resource "google_storage_bucket_acl" "tfer--starmap-002D-archive" {
  bucket = "starmap-archive"
}

resource "google_storage_bucket_acl" "tfer--starmap-002D-dev" {
  bucket = "starmap-dev"
}

resource "google_storage_bucket_acl" "tfer--starmap-002D-processing" {
  bucket = "starmap-processing"
}

resource "google_storage_bucket_acl" "tfer--starmap-002D-prod" {
  bucket = "starmap-prod"
}

resource "google_storage_bucket_acl" "tfer--starmap-002D-viewer" {
  bucket = "starmap-viewer"
}

resource "google_storage_bucket_acl" "tfer--us-002E-artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "us.artifacts.starmap-251322.appspot.com"
}
