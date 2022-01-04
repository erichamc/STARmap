starmap_image_tag = "2021.12.16"

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 1 },
  "cpu-45" : { "memory" : "10G", "replicas" : 0 },
  "gpu-21" : { "memory" : "10G", "replicas" : 0 },
  "segment-90" : { "memory" : "10G", "replicas" : 0 },
  "stitch" : { "memory" : "10G", "replicas" : 0 },
}

aws_region = "us-west-1"
