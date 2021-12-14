variable "project" {
  type = string
}

variable "domain" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "cluster_region" {
  type = string
}

variable "cluster_zone" {
  type = string
}

variable "gpu_node_zones" {
  type = list(string)
}

variable "db_authorized_networks" {
  description = "The networks that can connect to cloudsql"
  type        = list(any)
  default     = []
}

variable "db_pass" {
  type        = string
  description = "Password for database.  If left null, a random password will be assigned."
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

variable "storage_force_destroy" {
  description = "Destroy data in processing and viewer GCS buckets when destroying resources."
  default     = false
}
