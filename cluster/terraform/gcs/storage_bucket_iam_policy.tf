resource "google_storage_bucket_iam_policy" "tfer--artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "b/artifacts.starmap-251322.appspot.com"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--datajoint" {
  bucket = "b/datajoint"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "serviceAccount:starmap-prod@starmap-251322.iam.gserviceaccount.com"
      ],
      "role": "roles/storage.admin"
    },
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--gcf-002D-sources-002D-580111596307-002D-us-002D-central1" {
  bucket = "b/gcf-sources-580111596307-us-central1"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--staging-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "b/staging.starmap-251322.appspot.com"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "b/starmap-251322.appspot.com"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--starmap-002D-archive" {
  bucket = "b/starmap-archive"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--starmap-002D-dev" {
  bucket = "b/starmap-dev"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322",
        "serviceAccount:project-580111596307@storage-transfer-service.iam.gserviceaccount.com"
      ],
      "role": "roles/storage.legacyBucketReader"
    },
    {
      "members": [
        "serviceAccount:project-580111596307@storage-transfer-service.iam.gserviceaccount.com",
        "serviceAccount:starmap-prod@starmap-251322.iam.gserviceaccount.com"
      ],
      "role": "roles/storage.objectAdmin"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--starmap-002D-processing" {
  bucket = "b/starmap-processing"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    },
    {
      "members": [
        "serviceAccount:starmap-prod@starmap-251322.iam.gserviceaccount.com"
      ],
      "role": "roles/storage.legacyObjectOwner"
    },
    {
      "members": [
        "serviceAccount:starmap-prod@starmap-251322.iam.gserviceaccount.com"
      ],
      "role": "roles/storage.objectAdmin"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--starmap-002D-prod" {
  bucket = "b/starmap-prod"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    },
    {
      "members": [
        "serviceAccount:starmap-prod@starmap-251322.iam.gserviceaccount.com"
      ],
      "role": "roles/storage.objectViewer"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--starmap-002D-viewer" {
  bucket = "b/starmap-viewer"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "serviceAccount:starmap-251322@appspot.gserviceaccount.com"
      ],
      "role": "roles/iam.securityReviewer"
    },
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    },
    {
      "members": [
        "serviceAccount:580111596307-compute@developer.gserviceaccount.com"
      ],
      "role": "roles/storage.objectCreator"
    },
    {
      "members": [
        "serviceAccount:580111596307-compute@developer.gserviceaccount.com",
        "serviceAccount:starmap-251322@appspot.gserviceaccount.com",
        "user:croat@stanford.edu",
        "user:cym@stanford.edu",
        "user:erichamc@gmail.com",
        "user:richman@stanford.edu",
        "user:we.allen@gmail.com"
      ],
      "role": "roles/storage.objectViewer"
    }
  ]
}
POLICY
}

resource "google_storage_bucket_iam_policy" "tfer--us-002E-artifacts-002E-starmap-002D-251322-002E-appspot-002E-com" {
  bucket = "b/us.artifacts.starmap-251322.appspot.com"

  policy_data = <<POLICY
{
  "bindings": [
    {
      "members": [
        "projectEditor:starmap-251322",
        "projectOwner:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketOwner"
    },
    {
      "members": [
        "projectViewer:starmap-251322"
      ],
      "role": "roles/storage.legacyBucketReader"
    }
  ]
}
POLICY
}
