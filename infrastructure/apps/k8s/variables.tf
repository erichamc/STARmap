variable "project" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "starmap_image_tag" {
  type = string
}

variable "admin_users" {
  type = list(string)
}

variable "allowed_users" {
  type = list(string)
}

variable "runner_replicas" {
  type = map(number)
  default = {
    "local" : 0,
    "cpu-7" : 0,
    "cpu-21" : 0,
    "cpu-45" : 0,
    "gpu-21" : 0,
    "gpu-45" : 0,
    "segment-90" : 0,
    "stitch" : 0,
  }
}

// External configuration and credentails.
variable "aws_region" {
  type = string
}

variable "aws_access_key_id" {
  type = string
}

variable "aws_secret_access_key" {
  type = string
}

variable "google_client_id" {
  type = string
}

variable "google_client_secret" {
  type = string
}

variable "google_storage_bucket_starmap_processing" {
  type = string
}

variable "google_storage_bucket_starmap_viewer" {
  type = string
}

variable "google_dns_record_set_viewer_name" {
  type = string
}

variable "google_dns_record_set_jhub_name" {
  type = string
}

variable "google_compute_address_jhub_address" {
  type = string
}

variable "google_compute_global_address_frontend_name" {
  type = string
}

variable "google_compute_managed_ssl_certificate_frontend_name" {
  type = string
}

variable "google_sql_database_instance_starmap_db_instance_name" {
  type = string
}

variable "google_sql_database_instance_starmap_db_instance_private_ip_address" {
  type = string
}

variable "google_sql_user_dj_user_name" {
  type = string
}

variable "google_sql_user_dj_user_password" {
  type = string
}

variable "gcs_readonly_private_key" {
  type = string
}
