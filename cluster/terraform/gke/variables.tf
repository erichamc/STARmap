variable "project" {
  type    = string
  default = "starmap-251322"
}

variable "cluster_name" {
  type    = string
  default = "starmap-prod-20201008"
}

variable "cluster_location" {
  type    = string
  default = "us-central1-f"
}

variable "node_locations" {
  type    = list(string)
  default = ["us-central1-a", "us-central1-b"]
}

# This is generally cluster_location + node_locations
variable "gpu_node_locations" {
  type    = list(string)
  default = ["us-central1-b", "us-central1-a", "us-central1-f"]
}

data "terraform_remote_state" "networks" {
  backend = "local"

  config = {
    path = "../../terraform/networks/terraform.tfstate"
  }
}

data "terraform_remote_state" "subnetworks" {
  backend = "local"

  config = {
    path = "../../terraform/subnetworks/terraform.tfstate"
  }
}
