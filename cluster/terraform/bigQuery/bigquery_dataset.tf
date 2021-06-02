resource "google_bigquery_dataset" "tfer--starmap-002D-251322-003A-Billing" {
  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }

  access {
    role          = "READER"
    special_group = "projectReaders"
  }

  access {
    role          = "WRITER"
    special_group = "projectWriters"
  }

  access {
    role          = "OWNER"
    user_by_email = "billing-export-bigquery@system.gserviceaccount.com"
  }

  access {
    role          = "OWNER"
    user_by_email = "croat@stanford.edu"
  }

  dataset_id                      = "Billing"
  default_partition_expiration_ms = "0"
  default_table_expiration_ms     = "31536000000"
  delete_contents_on_destroy      = "false"
  location                        = "US"
  project                         = "starmap-251322"
}
