resource "google_compute_firewall" "tfer--allow-002D-dask-002D-client" {
  allow {
    ports    = ["8787"]
    protocol = "tcp"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "allow-dask-client"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["dask-client"]
}

resource "google_compute_firewall" "tfer--allow-002D-http" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "allow-http"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["http-server"]
}

resource "google_compute_firewall" "tfer--default-002D-allow-002D-http" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "default-allow-http"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["http-server"]
}

resource "google_compute_firewall" "tfer--default-002D-allow-002D-https" {
  allow {
    ports    = ["443"]
    protocol = "tcp"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "default-allow-https"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["https-server"]
}

resource "google_compute_firewall" "tfer--default-002D-allow-002D-icmp" {
  allow {
    protocol = "icmp"
  }

  description   = "Allow ICMP from anywhere"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "default-allow-icmp"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "65534"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
}

resource "google_compute_firewall" "tfer--default-002D-allow-002D-internal" {
  allow {
    ports    = ["0-65535"]
    protocol = "tcp"
  }

  allow {
    ports    = ["0-65535"]
    protocol = "udp"
  }

  allow {
    protocol = "icmp"
  }

  description   = "Allow internal traffic on the default network"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "default-allow-internal"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "65534"
  project       = "starmap-251322"
  source_ranges = ["10.128.0.0/9"]
}

resource "google_compute_firewall" "tfer--default-002D-allow-002D-rdp" {
  allow {
    ports    = ["3389"]
    protocol = "tcp"
  }

  description   = "Allow RDP from anywhere"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "default-allow-rdp"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "65534"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
}

resource "google_compute_firewall" "tfer--default-002D-allow-002D-ssh" {
  allow {
    ports    = ["22"]
    protocol = "tcp"
  }

  description   = "Allow SSH from anywhere"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "default-allow-ssh"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "65534"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
}

resource "google_compute_firewall" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-b62934de-002D-all" {
  allow {
    protocol = "sctp"
  }

  allow {
    protocol = "udp"
  }

  allow {
    protocol = "esp"
  }

  allow {
    protocol = "icmp"
  }

  allow {
    protocol = "tcp"
  }

  allow {
    protocol = "ah"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "gke-starmap-prod-20201008-b62934de-all"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["10.4.0.0/14"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-b62934de-002D-ssh" {
  allow {
    ports    = ["22"]
    protocol = "tcp"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "gke-starmap-prod-20201008-b62934de-ssh"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["35.224.26.244/32"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-b62934de-002D-vms" {
  allow {
    protocol = "icmp"
  }

  allow {
    ports    = ["1-65535"]
    protocol = "udp"
  }

  allow {
    ports    = ["1-65535"]
    protocol = "tcp"
  }

  direction     = "INGRESS"
  disabled      = "false"
  name          = "gke-starmap-prod-20201008-b62934de-vms"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["10.128.0.0/9", "10.0.0.0/22"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-00dcd243808fcf95-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"00dcd243808fcf95\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-00dcd243808fcf95-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["130.211.0.0/22", "209.85.204.0/22", "35.191.0.0/16", "209.85.152.0/22"]
  target_tags   = ["gke-starmap2-e8b952f7-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-10f1727704cd3b88-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"10f1727704cd3b88\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-10f1727704cd3b88-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.152.0/22", "209.85.204.0/22", "35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["gke-starmap-c2e6eb27-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-1583c8c93ecf0b54-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"1583c8c93ecf0b54\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-1583c8c93ecf0b54-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.204.0/22", "130.211.0.0/22", "209.85.152.0/22", "35.191.0.0/16"]
  target_tags   = ["gke-starmap-0912e577-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-2780146e338fb238-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"2780146e338fb238\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-2780146e338fb238-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["35.191.0.0/16", "209.85.204.0/22", "130.211.0.0/22", "209.85.152.0/22"]
  target_tags   = ["gke-starmap-a766a5b3-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-28f6be77a01fe33b-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"28f6be77a01fe33b\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-28f6be77a01fe33b-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["35.191.0.0/16", "130.211.0.0/22", "209.85.152.0/22", "209.85.204.0/22"]
  target_tags   = ["gke-starmap-987f1057-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-2b26363f81750b63-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"2b26363f81750b63\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-2b26363f81750b63-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.204.0/22", "209.85.152.0/22", "130.211.0.0/22", "35.191.0.0/16"]
  target_tags   = ["gke-starmap-prod-20201003-5c396d77-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-3c6a0cc36ef2a999-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"3c6a0cc36ef2a999\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-3c6a0cc36ef2a999-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.204.0/22", "35.191.0.0/16", "209.85.152.0/22", "130.211.0.0/22"]
  target_tags   = ["gke-starmap2-f4b0814a-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-80605fb9e8863b0a-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"80605fb9e8863b0a\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-80605fb9e8863b0a-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.204.0/22", "209.85.152.0/22", "35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["gke-starmap-170a2dfd-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-89a5d8f7cb890784-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"89a5d8f7cb890784\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-89a5d8f7cb890784-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["35.191.0.0/16", "209.85.152.0/22", "209.85.204.0/22", "130.211.0.0/22"]
  target_tags   = ["gke-starmap2-ada4f18b-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-9963bf2a411c66d9-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"9963bf2a411c66d9\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-9963bf2a411c66d9-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.152.0/22", "209.85.204.0/22", "35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["gke-starmap-90db7ae9-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-a946803fa3bf5c72-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"a946803fa3bf5c72\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-a946803fa3bf5c72-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.152.0/22", "130.211.0.0/22", "209.85.204.0/22", "35.191.0.0/16"]
  target_tags   = ["gke-starmap-118e2bb4-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-af86eecf99f1b29a-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"af86eecf99f1b29a\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-af86eecf99f1b29a-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["130.211.0.0/22", "209.85.152.0/22", "209.85.204.0/22", "35.191.0.0/16"]
  target_tags   = ["gke-starmap-9c0a8f49-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-b338687b18246584-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"b338687b18246584\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-b338687b18246584-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.152.0/22", "209.85.204.0/22", "35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-c3b43a6d9f8213b6-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"c3b43a6d9f8213b6\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-c3b43a6d9f8213b6-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["130.211.0.0/22", "209.85.204.0/22", "35.191.0.0/16", "209.85.152.0/22"]
  target_tags   = ["gke-starmap-b11eb690-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-c6260bc597ebebc3-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"c6260bc597ebebc3\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-c6260bc597ebebc3-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["130.211.0.0/22", "35.191.0.0/16", "209.85.152.0/22", "209.85.204.0/22"]
  target_tags   = ["gke-starmap-69c11314-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-cfea2a2e8a2f1a90-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"cfea2a2e8a2f1a90\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-cfea2a2e8a2f1a90-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.152.0/22", "209.85.204.0/22", "130.211.0.0/22", "35.191.0.0/16"]
  target_tags   = ["gke-starmap2-4a505d2a-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-d8dc6c4a94c522ae-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"d8dc6c4a94c522ae\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-d8dc6c4a94c522ae-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.204.0/22", "209.85.152.0/22", "35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["gke-starmap-12cb4d5e-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fb628b2a914d50a9-002D-node-002D-http-002D-hc" {
  allow {
    ports    = ["10256"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/cluster-id\":\"fb628b2a914d50a9\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fb628b2a914d50a9-node-http-hc"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["209.85.152.0/22", "209.85.204.0/22", "35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["gke-starmap-ca3d33ef-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a33e39ca98b5e4e43901de4e1a2506be" {
  allow {
    ports    = ["443", "80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"starmap/proxy-public\", \"kubernetes.io/service-ip\":\"35.224.124.93\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a33e39ca98b5e4e43901de4e1a2506be"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a35b15de9535811ea89c942010a80005" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/happy-panda-starmap-dask-jupyter\", \"kubernetes.io/service-ip\":\"35.222.131.165\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a35b15de9535811ea89c942010a80005"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-ca3d33ef-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a4a29cab05cbc11ea98f442010a80012" {
  allow {
    ports    = ["8786", "80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/happy-panda-starmap-dask-scheduler\", \"kubernetes.io/service-ip\":\"130.211.208.239\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a4a29cab05cbc11ea98f442010a80012"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-69c11314-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a7274bd8c120641efa3c6a754b5a8c8d" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"dhub/frontend-2-public\", \"kubernetes.io/service-ip\":\"34.70.1.82\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a7274bd8c120641efa3c6a754b5a8c8d"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a74a1ff2250e811eab0e642010a800fe" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/happy-panda-starmap-dask-jupyter\", \"kubernetes.io/service-ip\":\"35.224.88.57\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a74a1ff2250e811eab0e642010a800fe"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap2-ada4f18b-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a9ba29c8d3d5311ea846242010a8001b" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/sad-panda-starmap-dask-jupyter\", \"kubernetes.io/service-ip\":\"130.211.117.151\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a9ba29c8d3d5311ea846242010a8001b"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-c2e6eb27-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a9ba98dcb36c6471286b7de49a3d76e9" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"frontend/frontend-public\", \"kubernetes.io/service-ip\":\"34.70.1.82\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a9ba98dcb36c6471286b7de49a3d76e9"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-prod-20201003-5c396d77-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a9be61d09599f11ea801f42010a80007" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/happy-panda-starmap-dask-jupyter\", \"kubernetes.io/service-ip\":\"35.232.102.189\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a9be61d09599f11ea801f42010a80007"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-b11eb690-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a9be96fa3599f11ea801f42010a80007" {
  allow {
    ports    = ["8786", "80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/happy-panda-starmap-dask-scheduler\", \"kubernetes.io/service-ip\":\"35.232.127.50\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a9be96fa3599f11ea801f42010a80007"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-b11eb690-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-a9fc5e30628314a11a58aa8d66237ba8" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"starmap/starchart-frontend\", \"kubernetes.io/service-ip\":\"34.70.1.82\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-a9fc5e30628314a11a58aa8d66237ba8"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-aafc701bcbb1911eaad9842010a8001d" {
  allow {
    ports    = ["443", "80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"jupyterhub/proxy-public\", \"kubernetes.io/service-ip\":\"35.224.124.93\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-aafc701bcbb1911eaad9842010a8001d"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-12cb4d5e-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-ac10254fd3ce511ea940342010a80008" {
  allow {
    ports    = ["8786", "80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"default/sad-panda-starmap-dask-scheduler\", \"kubernetes.io/service-ip\":\"35.232.23.249\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-ac10254fd3ce511ea940342010a80008"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-90db7ae9-node"]
}

resource "google_compute_firewall" "tfer--k8s-002D-fw-002D-aca73b8f1058b4e8fb36d9f7437c075e" {
  allow {
    ports    = ["80"]
    protocol = "tcp"
  }

  description   = "{\"kubernetes.io/service-name\":\"starmap/starchart-viewer\", \"kubernetes.io/service-ip\":\"35.232.78.237\"}"
  direction     = "INGRESS"
  disabled      = "false"
  name          = "k8s-fw-aca73b8f1058b4e8fb36d9f7437c075e"
  network       = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority      = "1000"
  project       = "starmap-251322"
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["gke-starmap-prod-20201008-b62934de-node"]
}
