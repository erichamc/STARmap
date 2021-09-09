variable "project" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "cluster_region" {
  type = string
}

variable "db_instance" {
  type = string
}

variable "db_name" {
  type = string
}

variable "db_ip_address" {
  type = string
}

variable "starmap_image_tag" {
  type = string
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

variable "db_pass" {
  type        = string
  description = "Password for database user.  If left null, a random password will be assigned."
  default     = null
}

variable "prod_bucket" {
  type    = string
  default = null
}

variable "allowed_users" {
  description = "Members with access to the cluster resources (JHub, GCS Buckets, etc)"
  type        = list(string)
}

variable "admin_users" {
  description = "Members with admin access to the cluster resources (JHub, GCS Buckets, etc)"
  type        = list(string)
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

variable "dns_zone_name" {
  type = string
}

variable "dns_zone_dns_name" {
  type = string
}

variable "cluster_endpoint" {
  type = string
}

variable "cluster_certificate" {
  type = string
}
