starmap_image_tag = "2021.12.11"

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 1 },
  "cpu-45" : { "memory" : "10G", "replicas" : 3 },
  "gpu-21" : { "memory" : "10G", "replicas" : 3 },
  "segment-90" : { "memory" : "10G", "replicas" : 3 },
  "stitch" : { "memory" : "10G", "replicas" : 3 },
}

aws_region = "us-west-1"
