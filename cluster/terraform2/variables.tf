variable "project" {
  type = string
}

variable "cluster_region" {
  type    = string
  default = "us-central1"
}

variable "cluster_zone" {
  type    = string
  default = "us-central1-f"
}

# gpu_node_zones usually includes cluster_zone plus other zones, allowing
# gpu-based node pools, which are constrained, to find nodes in other
# zones.
variable "gpu_node_zones" {
  type    = list(string)
  default = ["us-central1-b", "us-central1-a", "us-central1-f"]
}

variable "cluster_name" {
  type = string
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

variable "runner_enabled" {
  type    = string
  default = true
}

variable "starmap_image_tag" {
  type = string
}
