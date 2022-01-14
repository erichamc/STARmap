resource "google_vpc_access_connector" "cloud_function_sql" {
  name          = "cfsql-${var.cluster_name}"
  network       = var.network_name
  ip_cidr_range = "10.8.0.0/28"
}

data "archive_file" "cloud_function_archive" {
  type        = "zip"
  source_dir  = "${path.module}/code"
  output_path = "/tmp/done_file_monitor.zip"
}

resource "google_storage_bucket_object" "cloud_function_archive_object" {
  bucket = var.gcs_bucket_processing
  name   = "cloud_functions/done_file_monitor.${data.archive_file.cloud_function_archive.output_md5}.zip"
  source = data.archive_file.cloud_function_archive.output_path
}

resource "google_cloudfunctions_function" "done_file_by_trigger" {
  name        = "done_file_by_trigger-${var.cluster_name}"
  description = "Inserts acquisition metadata into StarMap database when new done file detected."

  count = var.enable_done_file_monitor ? 1 : 0

  event_trigger {
    event_type = "google.storage.object.finalize"
    resource   = var.gcs_bucket_data
  }

  entry_point           = "done_file_by_trigger"
  source_archive_bucket = google_storage_bucket_object.cloud_function_archive_object.bucket
  source_archive_object = google_storage_bucket_object.cloud_function_archive_object.name
  runtime               = "python38"

  vpc_connector         = google_vpc_access_connector.cloud_function_sql.id
  service_account_email = var.gcs_readonly_email

  environment_variables = {
    STARMAP_DB = var.db_name
    DJ_HOST    = var.db_instance_private_ip
    DJ_USER    = var.db_user_name
    DJ_PASS    = var.db_user_password
  }
}

resource "google_cloudfunctions_function" "done_file_by_http" {
  name        = "done_file_by_http-${var.cluster_name}"
  description = "Inserts acquisition metadata into StarMap database via http request."

  trigger_http     = true
  ingress_settings = "ALLOW_ALL"

  entry_point           = "done_file_by_http"
  source_archive_bucket = google_storage_bucket_object.cloud_function_archive_object.bucket
  source_archive_object = google_storage_bucket_object.cloud_function_archive_object.name
  runtime               = "python38"

  vpc_connector         = google_vpc_access_connector.cloud_function_sql.id
  service_account_email = var.gcs_readonly_email

  environment_variables = {
    STARMAP_DB = var.db_name
    DJ_HOST    = var.db_instance_private_ip
    DJ_USER    = var.db_user_name
    DJ_PASS    = var.db_user_password
  }
}

# Make done_file_by_http public
# IAM entry for all users to invoke the function
resource "google_cloudfunctions_function_iam_member" "invoker" {
  project        = google_cloudfunctions_function.done_file_by_http.project
  region         = google_cloudfunctions_function.done_file_by_http.region
  cloud_function = google_cloudfunctions_function.done_file_by_http.name

  role   = "roles/cloudfunctions.invoker"
  member = "allUsers"
}
