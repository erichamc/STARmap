starmap_image_tag = "2022.1.19"

enable_done_file_monitor = false

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 0 },
  "cpu-45" : { "memory" : "21G", "replicas" : 0 },
  "gpu-21" : { "memory" : "10G", "replicas" : 0 },
  "gpu-45" : { "memory" : "10G", "replicas" : 0 },
  "segment-45" : { "memory" : "10G", "replicas" : 0 },
  "stitch" : { "memory" : "10G", "replicas" : 0 },
}

aws_region = "us-west-1"
