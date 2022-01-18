variable "starmap_image_tag" {
  type = string
}

variable "runner_specs" {
  type = map(any)
  default = {
    "local" : { "memory" : "45G", "replicas" : 0 },
    "cpu" : { "memory" : "21G", "replicas" : 0 },
    "cpu-2" : { "memory" : "10G", "replicas" : 0 },
    "gpu-21" : { "memory" : "10G", "replicas" : 0 },
    "gpu-45" : { "memory" : "10G", "replicas" : 0 },
    "segment-45" : { "memory" : "10G", "replicas" : 0 },
    "stitch" : { "memory" : "10G", "replicas" : 0 },
  }
}

// External configuration and credentails.
variable "aws_region" {
  type = string
}

variable "aws_access_key_id" {
  type = string
}

variable "aws_secret_access_key" {
  type = string
}

variable "google_client_id" {
  type = string
}

variable "google_client_secret" {
  type = string
}

variable "enable_done_file_monitor" {
  default = true
}
