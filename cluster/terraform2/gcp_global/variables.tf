variable "project" {
  type = string
}

variable "cluster_region" {
  type = string
}

variable "starmap_image_tag" {
  type = string
}

variable "viewer_url" {
  description = "URL where data viewer will be served.  It's CNAME record needs to point to ghs.googlehosted.com"
  type        = string
}
