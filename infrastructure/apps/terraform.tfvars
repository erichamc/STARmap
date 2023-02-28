starmap_image_tag = "2023.2.27.10"

enable_done_file_monitor = false

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 2},
  "cpu" : { "memory" : "10G", "replicas" : 2},
  "cpu-2" : { "memory" : "10G", "replicas" : 2},
  "gpu" : { "memory" : "10G", "replicas" : 2},
  "gpu-2" : { "memory" : "10G", "replicas" : 2},
  "decode" : { "memory" : "10G", "replicas" : 1},
  "segment" : { "memory" : "10G", "replicas" : 2},
  "stitch" : { "memory" : "10G", "replicas" : 2},
}

aws_region = "us-west-1"
