resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-0be4c533-002D-h52u" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre"
  name                      = "gke-starmap-prod-2020100-manager-pool-0be4c533-h52u"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-2rs8" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-2rs8"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-2rvv" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-2rvv"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-5rwl" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-5rwl"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-6rnt" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-6rnt"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-6xd6" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-6xd6"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-7gw6" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-7gw6"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-bqx1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-bqx1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-dbzg" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-dbzg"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-dl3t" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-dl3t"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-hvgb" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-hvgb"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-j4h2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-j4h2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-kjh6" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-kjh6"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-l2q2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-l2q2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-nzbh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-nzbh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-pbc9" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-pbc9"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-ppnd" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-ppnd"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-qbl4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-qbl4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-rssg" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-rssg"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-wtgf" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-wtgf"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-xqjj" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-xqjj"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-xxgp" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-xxgp"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-1q1d" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-1q1d"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-1wwb" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-1wwb"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-31tx" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-31tx"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-3bwb" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3bwb"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-3q6c" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3q6c"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-3q8n" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3q8n"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-3sws" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3sws"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-4k72" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-4k72"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-6t8k" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-6t8k"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-9c71" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-9c71"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-9pvc" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-9pvc"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-9skb" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-9skb"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-c63p" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-c63p"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-dskh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-dskh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-f9jw" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-f9jw"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-j3x4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-j3x4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-j493" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-j493"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-jj4p" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-jj4p"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-jt7q" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-jt7q"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-k8dw" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-k8dw"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-kb3z" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-kb3z"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-kvzs" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-kvzs"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-mlvr" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-mlvr"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-n5cj" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-n5cj"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-rm44" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-rm44"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-srdg" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-srdg"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-srw9" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-srw9"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-xdt2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-xdt2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-0t3b" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-0t3b"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-4pl4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-4pl4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-5wbn" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-5wbn"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-72kn" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-72kn"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-bgrp" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-bgrp"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-c23b" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-c23b"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-dppw" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-dppw"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-h5kh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-h5kh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-pfjc" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-pfjc"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-wr7z" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-wr7z"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-073e8e44-002D-0g2d" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-stitch-073e8e44-0g2d"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "5000"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-073e8e44-002D-f4hw" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-stitch-073e8e44-f4hw"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "5000"
  type                      = "pd-standard"
  zone                      = "us-central1-a"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-954b7b00-002D-s6c5" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre"
  name                      = "gke-starmap-prod-2020100-manager-pool-954b7b00-s6c5"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-954b7b00-002D-vymw" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre"
  name                      = "gke-starmap-prod-2020100-manager-pool-954b7b00-vymw"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-25pr" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-25pr"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-4h8b" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-4h8b"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-6gdf" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-6gdf"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-6qx1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-6qx1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-7j0l" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-7j0l"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-brg1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-brg1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-cb05" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-cb05"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-cx0j" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-cx0j"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-dp5s" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-dp5s"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-f2xt" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-f2xt"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-fdz3" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-fdz3"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-gs3z" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-gs3z"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-lgc7" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-lgc7"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-lzxj" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-lzxj"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-mrnk" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-mrnk"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-nkk9" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-nkk9"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-qpbv" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-qpbv"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-r2lk" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-r2lk"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-r2w8" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-r2w8"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-t9s8" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-t9s8"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-wf8s" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-wf8s"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-xr5w" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-xr5w"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-5tbz" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-5tbz"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-9pd3" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-9pd3"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-b6s4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-b6s4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-bnmn" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-bnmn"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-g71j" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-g71j"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-k4s1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-k4s1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-l6p0" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-l6p0"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-lhfr" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-lhfr"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-mh40" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-mh40"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-ng2j" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-ng2j"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-p0l2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-p0l2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-rfj1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-rfj1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-v6t0" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-v6t0"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-xfw1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-xfw1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-hb28" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-hb28"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-rqbs" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-rqbs"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-sdth" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-sdth"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-v4m9" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-v4m9"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-xrd1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-xrd1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-0705843d-002D-4psx" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-stitch-0705843d-4psx"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "5000"
  type                      = "pd-standard"
  zone                      = "us-central1-b"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-e2222ce0-002D-9wm8" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre"
  name                      = "gke-starmap-prod-202-jhub-user-pool-s-e2222ce0-9wm8"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201-002D-pvc-002D-621918cd-002D-5193-002D-46b2-002D-bdfe-002D-404ca4a1955f" {
  description               = "{\"kubernetes.io/created-for/pv/name\":\"pvc-621918cd-5193-46b2-bdfe-404ca4a1955f\",\"kubernetes.io/created-for/pvc/name\":\"hub-db-dir\",\"kubernetes.io/created-for/pvc/namespace\":\"starmap\"}"
  name                      = "gke-starmap-prod-20201-pvc-621918cd-5193-46b2-bdfe-404ca4a1955f"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "1"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201-002D-pvc-002D-cadd6239-002D-defc-002D-4fd0-002D-89ae-002D-4e838a9570ee" {
  description               = "{\"kubernetes.io/created-for/pv/name\":\"pvc-cadd6239-defc-4fd0-89ae-4e838a9570ee\",\"kubernetes.io/created-for/pvc/name\":\"claim-erichamc\",\"kubernetes.io/created-for/pvc/namespace\":\"starmap\"}"
  name                      = "gke-starmap-prod-20201-pvc-cadd6239-defc-4fd0-89ae-4e838a9570ee"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201-002D-pvc-002D-e592f749-002D-1a11-002D-4615-002D-bcaf-002D-44362876cabc" {
  description               = "{\"kubernetes.io/created-for/pv/name\":\"pvc-e592f749-1a11-4615-bcaf-44362876cabc\",\"kubernetes.io/created-for/pvc/name\":\"claim-weallen\",\"kubernetes.io/created-for/pvc/namespace\":\"starmap\"}"
  name                      = "gke-starmap-prod-20201-pvc-e592f749-1a11-4615-bcaf-44362876cabc"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201-002D-pvc-002D-eea09271-002D-56d9-002D-4597-002D-b110-002D-dd88cc969732" {
  description               = "{\"kubernetes.io/created-for/pv/name\":\"pvc-eea09271-56d9-4597-b110-dd88cc969732\",\"kubernetes.io/created-for/pvc/name\":\"claim-chrisroat\",\"kubernetes.io/created-for/pvc/namespace\":\"starmap\"}"
  name                      = "gke-starmap-prod-20201-pvc-eea09271-56d9-4597-b110-dd88cc969732"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-53b60a23-002D-1krd" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre"
  name                      = "gke-starmap-prod-2020100-manager-pool-53b60a23-1krd"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-53b60a23-002D-q6ck" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre"
  name                      = "gke-starmap-prod-2020100-manager-pool-53b60a23-q6ck"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "50"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-0v7l" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-0v7l"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-0w49" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-0w49"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-2gvb" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-2gvb"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-3msk" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-3msk"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-493j" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-493j"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-77sz" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-77sz"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-84m2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-84m2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-91t4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-91t4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-brdh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-brdh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-fflh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-fflh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-hl3d" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-hl3d"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-jcg5" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-jcg5"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-mmnh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-mmnh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-mt3r" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-mt3r"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-pc3m" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-pc3m"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-pv59" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-pv59"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-qdp2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-qdp2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-s25p" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-s25p"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-s29r" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-s29r"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-spgd" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-spgd"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-t0q2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-t0q2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-vhd2" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-vhd2"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "200"
  type                      = "pd-ssd"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-08g7" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-08g7"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-0rkq" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-0rkq"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-1b1g" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-1b1g"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-1qpj" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-1qpj"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-2tfx" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-2tfx"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-49xw" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-49xw"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-4qr9" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-4qr9"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-55bb" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-55bb"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-57nr" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-57nr"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-58q3" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-58q3"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-8k49" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-8k49"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-8p4j" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-8p4j"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-8vmh" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-8vmh"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-975r" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-975r"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-b804" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-b804"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-b94r" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-b94r"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-d641" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-d641"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-f4gf" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-f4gf"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-f9xn" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-f9xn"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-gps8" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-gps8"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-h452" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-h452"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-jhpt" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-jhpt"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-jz1p" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-jz1p"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-k9m0" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-k9m0"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-kmz7" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-kmz7"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-kz8p" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-kz8p"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-l27p" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-l27p"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-l8xr" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-l8xr"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-lkcs" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-lkcs"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-pgrp" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-pgrp"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-pz1v" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-pz1v"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-qbph" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-qbph"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-qgrq" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-qgrq"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-s2mg" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-s2mg"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-sxm1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-sxm1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-tc12" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-tc12"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-tl0s" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-tl0s"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-v6f8" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-v6f8"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-vrbj" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-vrbj"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-w29q" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-w29q"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-w6d4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-w6d4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-wl4x" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-wl4x"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-xn6r" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-xn6r"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-igneous2-002D-b4a1fc2b-002D-v7s3" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-pre"
  name                      = "gke-starmap-prod-20201008-igneous2-b4a1fc2b-v7s3"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "10"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-1pzz" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-1pzz"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-4qvp" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-4qvp"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-89ch" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-89ch"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-8pfc" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-8pfc"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-8z7q" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-8z7q"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-b6t1" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-b6t1"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-cpqz" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-cpqz"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-fvmt" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-fvmt"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-g5lr" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-g5lr"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-nhc4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-nhc4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-rnmc" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-rnmc"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-vwt4" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-vwt4"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-wknj" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-wknj"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "100"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-f5015aae-002D-4nqv" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-stitch-f5015aae-4nqv"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "5000"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-f5015aae-002D-4sq0" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-stitch-f5015aae-4sq0"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "5000"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}

resource "google_compute_disk" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-f5015aae-002D-g284" {
  image                     = "https://www.googleapis.com/compute/v1/projects/gke-node-images/global/images/gke-1199-gke1400-cos-85-13310-1209-12-v210407-c-pre-nvda"
  name                      = "gke-starmap-prod-20201008-wrkr-stitch-f5015aae-g284"
  physical_block_size_bytes = "4096"
  project                   = "starmap-251322"
  provisioned_iops          = "0"
  size                      = "5000"
  type                      = "pd-standard"
  zone                      = "us-central1-f"
}
