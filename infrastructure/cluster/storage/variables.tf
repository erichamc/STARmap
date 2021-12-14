variable "project" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "cluster_region" {
  type = string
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

variable "force_destroy" {
  type        = bool
  description = "Destroy data in processing and viewer GCS buckets when destroying resources."
  default     = false
}
