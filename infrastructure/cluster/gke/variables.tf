variable "dns_zone_name" {
  type = string
}

variable "dns_zone_dns_name" {
  type = string
}

variable "network_id" {
  type = string
}

variable "subnetwork_id" {
  type = string
}

variable "cluster_name" {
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

variable "starmap_image_tag" {
  type = string
}
