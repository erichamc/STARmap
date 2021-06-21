variable "project" {
  type = string
}

variable "cluster_region" {
  type = string
}

variable "starmap_image_tag" {
  type = string
}

variable "domain" {
  type    = string
  default = "dlab.science"
}

variable "viewer_subdomain" {
  type    = string
  default = "viewer"

}
