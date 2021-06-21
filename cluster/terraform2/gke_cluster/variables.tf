// Global deployment information
data "terraform_remote_state" "gcp_global" {
  backend = "local"
  config = {
    path = "../gcp_global/terraform.tfstate"
  }
}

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

variable "db_user" {
  type    = string
  default = "dj_user"
}

variable "db_pass" {
  type        = string
  description = "Password for var.db_user.  If left null, a random password will be assigned."
  default     = null
}

variable "db_authorized_networks" {
  description = "The networks that can connect to cloudsql"
  type        = list(any)
  default     = []
}

variable "ngauth_server" {
  type    = string
  default = "https://starmap-251322.appspot.com"
}

variable "raw_bucket" {
  type    = string
  default = null
}

variable "processing_bucket" {
  type    = string
  default = null
}

variable "viewer_bucket" {
  type    = string
  default = null
}
