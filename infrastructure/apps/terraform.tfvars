starmap_image_tag = "2022.1.19"

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 1 },
  "cpu-45" : { "memory" : "21G", "replicas" : 5 },
  "gpu-21" : { "memory" : "10G", "replicas" : 2 },
  "gpu-45" : { "memory" : "10G", "replicas" : 2 },
  "segment-45" : { "memory" : "10G", "replicas" : 2 },
  "stitch" : { "memory" : "10G", "replicas" : 0 },
}

aws_region = "us-west-1"
