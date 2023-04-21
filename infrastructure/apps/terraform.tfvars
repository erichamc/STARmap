starmap_image_tag = "2023.3.12.5"

enable_done_file_monitor = false

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 0},
  "cpu" : { "memory" : "10G", "replicas" : 0},
  "cpu-2" : { "memory" : "10G", "replicas" : 0},
  "gpu" : { "memory" : "10G", "replicas" : 0},
  "gpu-2" : { "memory" : "10G", "replicas" : 0},
  "decode" : { "memory" : "10G", "replicas" : 0},
  "segment" : { "memory" : "10G", "replicas" : 0},
  "stitch" : { "memory" : "10G", "replicas" : 0},
}

aws_region = "us-west-1"
