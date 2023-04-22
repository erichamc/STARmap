starmap_image_tag = "2023.4.22.2"

enable_done_file_monitor = false

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 1},
  "cpu" : { "memory" : "10G", "replicas" : 1},
  "cpu-2" : { "memory" : "10G", "replicas" : 1},
  "gpu" : { "memory" : "10G", "replicas" : 1},
  "gpu-2" : { "memory" : "10G", "replicas" : 4},
  "decode" : { "memory" : "10G", "replicas" : 1},
  "segment" : { "memory" : "10G", "replicas" : 1},
  "stitch" : { "memory" : "10G", "replicas" : 1},
}

aws_region = "us-west-1"
