variable "cluster_name" {
  type = string
}

variable "gpu_node_zones" {
  type = list(string)
}

variable "db_user" {
  type = string
}

variable "db_pass" {
  type = string
}

variable "db_authorized_networks" {
  description = "The networks that can connect to cloudsql"
  type        = list(any)
  default     = []
}

variable "ngauth_server" {
  type = string
}
