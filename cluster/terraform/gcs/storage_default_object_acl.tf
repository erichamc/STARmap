resource "google_storage_default_object_acl" "tfer--artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket      = "artifacts.starmap-251322.appspot.com"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--datajoint" {
  bucket      = "datajoint"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--gcf-002D-sources-002D-580111596307-002D-us-002D-central1" {
  bucket      = "gcf-sources-580111596307-us-central1"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--staging-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket      = "staging.starmap-251322.appspot.com"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--starmap-002D-251322-002E-appspot-002E-com" {
  bucket      = "starmap-251322.appspot.com"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--starmap-002D-archive" {
  bucket      = "starmap-archive"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--starmap-002D-dev" {
  bucket      = "starmap-dev"
  role_entity = ["OWNER:project-owners-580111596307", "READER:project-viewers-580111596307", "OWNER:project-editors-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--starmap-002D-processing" {
  bucket      = "starmap-processing"
  role_entity = ["OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307", "READER:project-viewers-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--starmap-002D-prod" {
  bucket      = "starmap-prod"
  role_entity = ["READER:project-viewers-580111596307", "OWNER:project-editors-580111596307", "OWNER:project-owners-580111596307"]
}

resource "google_storage_default_object_acl" "tfer--starmap-002D-viewer" {
  bucket = "starmap-viewer"
}

resource "google_storage_default_object_acl" "tfer--us-002E-artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket      = "us.artifacts.starmap-251322.appspot.com"
  role_entity = ["OWNER:project-owners-580111596307", "READER:project-viewers-580111596307", "OWNER:project-editors-580111596307"]
}
