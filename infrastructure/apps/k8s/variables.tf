variable "project" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "cluster_region" {
  type = string
}

variable "igneous_sqs_queue_id" {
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

variable "runner_specs" {
  description = "Number of starmap runners to launch of each kind.  Each replica manages a dask cluster of that type."
  type        = map(any)
  default = {
    "local" : { "memory" : "10G", "replicas" : 1 },
    "cpu-45" : { "memory" : "10G", "replicas" : 0 },
    "gpu-21" : { "memory" : "10G", "replicas" : 0 },
    "gpu-45" : { "memory" : "10G", "replicas" : 0 },
    "segment-45" : { "memory" : "10G", "replicas" : 0 },
    "stitch" : { "memory" : "10G", "replicas" : 0 },
  }
  validation {
    condition     = sum([for k, v in var.runner_specs : v["replicas"]]) > 0
    error_message = "Must have at least 1 runner_specs."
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

variable "gcs_bucket_processing" {
  type = string
}

variable "gcs_bucket_viewer" {
  type = string
}

variable "dns_viewer" {
  type = string
}

variable "dns_jhub" {
  type = string
}

variable "jhub_address" {
  type = string
}

variable "frontend_address_name" {
  type = string
}

variable "ssl_certificate_frontend" {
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

variable "gcs_readonly_private_key" {
  type = string
}

variable "gcs_readwrite_private_key" {
  type = string
}
