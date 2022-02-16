starmap_image_tag = "2022.2.3"

enable_done_file_monitor = false

runner_specs = {
  "local" : { "memory" : "45G", "replicas" : 2 },
  "cpu" : { "memory" : "10G", "replicas" : 4 },
  "cpu-2" : { "memory" : "10G", "replicas" : 2 },
  "gpu" : { "memory" : "10G", "replicas" : 2 },
  "gpu-2" : { "memory" : "10G", "replicas" : 4 },
  "stitch" : { "memory" : "10G", "replicas" : 12 },
}

aws_region = "us-west-1"
