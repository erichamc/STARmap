// Global deployment information
data "terraform_remote_state" "gcp_global" {
  backend = "local"
  config = {
    path = "../gcp_global/terraform.tfstate"
  }
}

// Information from underlying GKE cluster
data "terraform_remote_state" "gke_cluster" {
  backend = "local"
  config = {
    path = "../gke_cluster/terraform.tfstate"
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

variable "runners_enabled" {
  type = bool
}

variable "igneous_dockerhub_tag" {
  type  = string
  value = "sha256:3572417040509a33c303bb1464b84779372c7e969dc56ec859210351704502eb"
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

variable "jhub_url" {
  description = "URL for JupyterHub that is registered with a GitHub OAuth App for authentication."
  type        = string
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
