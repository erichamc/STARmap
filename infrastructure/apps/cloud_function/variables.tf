variable "cluster_name" {
  type = string
}

variable "gcs_bucket_data" {
  type = string
}

variable "gcs_bucket_processing" {
  type = string
}

variable "gcs_readonly_email" {
  type = string
}

variable "network_name" {
  type = string
}

variable "db_name" {
  type = string
}

variable "db_instance_private_ip" {
  type = string
}

variable "db_user_name" {
  type = string
}

variable "db_user_password" {
  type = string
}

variable "enable_done_file_monitor" {
  default = true
}
