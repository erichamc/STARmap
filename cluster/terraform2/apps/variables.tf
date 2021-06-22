// Information about underlying GKE cluster
data "terraform_remote_state" "cluster" {
  backend = "local"
  config = {
    path = "../cluster/terraform.tfstate"
  }
}

# Create some short local variables for some long remote variable names.
locals {
  cluster_name   = data.terraform_remote_state.cluster.outputs.cluster_name
  cluster_region = data.terraform_remote_state.cluster.outputs.cluster_region
  db_ip_address  = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_private_ip_address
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
    "mxnet-45" : 2,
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

variable "igneous_dockerhub_tag" {
  type    = string
  default = "sha256:3572417040509a33c303bb1464b84779372c7e969dc56ec859210351704502eb"
}

variable "ngauth_server" {
  type    = string
  default = "https://starmap-251322.appspot.com"
}

// External configuration and credentails.

variable "sqs_url" {
  type = string
}

variable "sqs_region_name" {
  type = string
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

// Internal secrets for security.

variable "frontend_secret_key" {
  type = string
}

variable "worker_token" {
  type = string
}

variable "jhub_token" {
  type = string
}
