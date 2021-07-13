// Information about underlying GKE cluster
data "terraform_remote_state" "cluster" {
  backend = "local"
  config = {
    path = "../cluster/terraform.tfstate"
  }
}

// Configuration variables.

variable "namespace" {
  type    = string
  default = "starmap"
}

variable "starmap_image_tag" {
  type = string
}

variable "runner_replicas" {
  type = map(number)
  default = {
    "local" : 4,
    "cpu-7" : 4,
    "cpu-21" : 2,
    "cpu-45" : 2,
    "gpu-21" : 2,
    "gpu-45" : 2,
    "segment-90" : 2,
    "stitch" : 6,
  }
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

variable "igneous_image" {
  type    = string
  default = "gcr.io/starmap-251322/igneous:2021.6.2"
  #  default = "seunglab/igneous@sha256:fb5078247fdb19c9b49be8bf33731fc44a2252cbe2ca5b83957bdecb9a242e83"
}

variable "access_group" {
  description = "Google Group used to control access to cluster resources."
  type        = string
}

variable "access_users" {
  description = "Members of the var.access_group, needed separately by Neuroglancer."
  type        = list(string)
}

// External configuration and credentails.
variable "aws_region" {
  type    = string
  default = "us-west-1"
}

variable "aws_access_key_id" {
  type = string
}

variable "aws_secret_access_key" {
  type = string
}

variable "frontend_client_id" {
  type = string
}

variable "frontend_client_secret" {
  type = string
}

variable "jhub_client_id" {
  type = string
}

variable "jhub_client_secret" {
  type = string
}
