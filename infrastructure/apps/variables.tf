variable "starmap_image_tag" {
  type = string
}

variable "runner_replicas" {
  # When launching a cluster, at least on of these should be non-zero, so that the database gets created immediately.
  description = "Number of starmap runners to launch of each kind.  Each replica manages a dask cluster of that type."
  type        = map(number)
  default = {
    "local" : 1,
    "cpu-7" : 0,
    "cpu-21" : 0,
    "cpu-45" : 0,
    "gpu-21" : 0,
    "gpu-45" : 0,
    "segment-90" : 0,
    "stitch" : 0,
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
