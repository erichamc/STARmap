variable "project" {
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

variable "cluster_name" {
  type = string
}

variable "db_authorized_networks" {
  description = "The networks that can connect to cloudsql"
  type        = list(any)
  default     = []
}
