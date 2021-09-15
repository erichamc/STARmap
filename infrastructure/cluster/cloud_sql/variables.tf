variable "cluster_name" {
  type = string
}

variable "network_id" {
  type        = string
  description = "Cluster network.  Used for private VPC connection to SQL instance."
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
