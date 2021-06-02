resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-26d168f7-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-l-26d168f7-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-l-26d168f7-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-d3bf942f-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-l-d3bf942f-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-l-d3bf942f-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-48842a4f-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-s-48842a4f-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-s-48842a4f-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-11175529-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-x-11175529-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-x-11175529-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-b1c3d8bc-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-x-b1c3d8bc-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-x-b1c3d8bc-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-0be4c533-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-manager-pool-0be4c533-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-manager-pool-0be4c533-h52u"]
  name        = "gke-starmap-prod-2020100-manager-pool-0be4c533-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-hvgb", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-ppnd", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-xqjj", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-7gw6", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-kjh6", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-l2q2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-pbc9", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-qbl4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-2rs8", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-2rvv", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-6rnt", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-j4h2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-bqx1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-dbzg", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-dl3t", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-xxgp", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-5rwl", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-6xd6", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-nzbh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-wtgf", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-rssg"]
  name        = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-31tx", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-4k72", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-9skb", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-jj4p", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-n5cj", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-xdt2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3sws", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3q8n", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-6t8k", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-9pvc", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-dskh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-1q1d", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3bwb", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-c63p", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-j3x4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-3q6c", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-9c71", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-j493", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-kvzs", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-rm44", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-srw9", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-1wwb", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-f9jw", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-srdg", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-k8dw", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-mlvr", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-kb3z", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-jt7q"]
  name        = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-h5kh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-0t3b", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-5wbn", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-bgrp", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-c23b", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-4pl4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-dppw", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-pfjc", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-72kn", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-wr7z"]
  name        = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-a-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-073e8e44-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-wrkr-stitch-073e8e44-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-stitch-073e8e44-f4hw", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-a/instances/gke-starmap-prod-20201008-wrkr-stitch-073e8e44-0g2d"]
  name        = "gke-starmap-prod-20201008-wrkr-stitch-073e8e44-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-a"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-4f9a60f3-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-l-4f9a60f3-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-l-4f9a60f3-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-899c11db-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-l-899c11db-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-l-899c11db-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-12fdc89f-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-s-12fdc89f-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-s-12fdc89f-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-06cf06e5-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-x-06cf06e5-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-x-06cf06e5-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-fdbe372f-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-x-fdbe372f-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-x-fdbe372f-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-954b7b00-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-manager-pool-954b7b00-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-manager-pool-954b7b00-s6c5", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-manager-pool-954b7b00-vymw"]
  name        = "gke-starmap-prod-2020100-manager-pool-954b7b00-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-cb05", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-fdz3", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-nkk9", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-r2w8", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-brg1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-f2xt", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-mrnk", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-6qx1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-qpbv", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-25pr", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-4h8b", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-6gdf", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-cx0j", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-lzxj", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-r2lk", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-t9s8", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-wf8s", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-xr5w", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-dp5s", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-7j0l", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-gs3z", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-lgc7"]
  name        = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-bnmn", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-rfj1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-xfw1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-lhfr", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-v6t0", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-5tbz", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-9pd3", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-b6s4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-g71j", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-l6p0", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-ng2j", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-k4s1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-mh40", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-p0l2"]
  name        = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-rqbs", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-sdth", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-hb28", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-v4m9", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-xrd1"]
  name        = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-b-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-0705843d-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-wrkr-stitch-0705843d-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-b/instances/gke-starmap-prod-20201008-wrkr-stitch-0705843d-4psx"]
  name        = "gke-starmap-prod-20201008-wrkr-stitch-0705843d-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-b"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-8bdfd443-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-l-8bdfd443-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-l-8bdfd443-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-c7024e6b-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-l-c7024e6b-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-l-c7024e6b-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-e2222ce0-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-s-e2222ce0-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-202-jhub-user-pool-s-e2222ce0-9wm8"]
  name        = "gke-starmap-prod-202-jhub-user-pool-s-e2222ce0-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-0aead0fe-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-x-0aead0fe-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-x-0aead0fe-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-84ce9eae-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-202-jhub-user-pool-x-84ce9eae-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  name        = "gke-starmap-prod-202-jhub-user-pool-x-84ce9eae-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-53b60a23-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-manager-pool-53b60a23-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-manager-pool-53b60a23-1krd", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-manager-pool-53b60a23-q6ck"]
  name        = "gke-starmap-prod-2020100-manager-pool-53b60a23-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-brdh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-mt3r", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-pc3m", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-s29r", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-t0q2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-3msk", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-2gvb", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-pv59", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-spgd", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-jcg5", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-fflh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-0v7l", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-77sz", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-84m2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-0w49", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-vhd2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-91t4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-hl3d", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-mmnh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-qdp2", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-s25p", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-493j"]
  name        = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-49xw", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-b804", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-b94r", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-kz8p", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-lkcs", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-qgrq", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-v6f8", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-w29q", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-57nr", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-pgrp", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-tc12", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-2tfx", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-8k49", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-975r", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-sxm1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-f4gf", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-k9m0", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-s2mg", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-jhpt", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-kmz7", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-w6d4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-0rkq", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-58q3", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-l8xr", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-l27p", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-qbph", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-8p4j", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-8vmh", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-gps8", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-h452", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-1b1g", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-pz1v", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-wl4x", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-1qpj", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-4qr9", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-d641", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-jz1p", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-vrbj", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-08g7", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-55bb", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-xn6r", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-f9xn", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-tl0s"]
  name        = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-igneous2-002D-b4a1fc2b-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-igneous2-b4a1fc2b-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-igneous2-b4a1fc2b-v7s3"]
  name        = "gke-starmap-prod-20201008-igneous2-b4a1fc2b-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-wrkr-gpu-5876772e-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-89ch", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-8z7q", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-b6t1", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-1pzz", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-8pfc", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-nhc4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-cpqz", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-fvmt", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-g5lr", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-rnmc", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-vwt4", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-4qvp", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-gpu-5876772e-wknj"]
  name        = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}

resource "google_compute_instance_group" "tfer--us-002D-central1-002D-f-002F-gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-f5015aae-002D-grp" {
  description = "This instance group is controlled by Instance Group Manager 'gke-starmap-prod-20201008-wrkr-stitch-f5015aae-grp'. To modify instances in this group, use the Instance Group Manager API: https://cloud.google.com/compute/docs/reference/latest/instanceGroupManagers"
  instances   = ["https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-stitch-f5015aae-4nqv", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-stitch-f5015aae-4sq0", "https://www.googleapis.com/compute/v1/projects/starmap-251322/zones/us-central1-f/instances/gke-starmap-prod-20201008-wrkr-stitch-f5015aae-g284"]
  name        = "gke-starmap-prod-20201008-wrkr-stitch-f5015aae-grp"
  network     = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/networks/default"
  project     = "starmap-251322"
  zone        = "us-central1-f"
}
