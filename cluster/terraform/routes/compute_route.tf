resource "google_compute_route" "tfer--default-002D-route-002D-03eed405dfd2fde3" {
  description = "Default local route to the subnetwork 10.148.0.0/20."
  dest_range  = "10.148.0.0/20"
  name        = "default-route-03eed405dfd2fde3"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-0db2a3f699638220" {
  description = "Default local route to the subnetwork 10.160.0.0/20."
  dest_range  = "10.160.0.0/20"
  name        = "default-route-0db2a3f699638220"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-19d7fd25a2f6baf6" {
  description = "Default local route to the subnetwork 10.190.0.0/20."
  dest_range  = "10.190.0.0/20"
  name        = "default-route-19d7fd25a2f6baf6"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-1eda6a12ceb750f2" {
  description = "Default local route to the subnetwork 10.140.0.0/20."
  dest_range  = "10.140.0.0/20"
  name        = "default-route-1eda6a12ceb750f2"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-1edf22220b414499" {
  description = "Default local route to the subnetwork 10.132.0.0/20."
  dest_range  = "10.132.0.0/20"
  name        = "default-route-1edf22220b414499"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-20bd6f7dc975963d" {
  description = "Default local route to the subnetwork 10.138.0.0/20."
  dest_range  = "10.138.0.0/20"
  name        = "default-route-20bd6f7dc975963d"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-250b9edb17f47065" {
  description = "Default local route to the subnetwork 10.178.0.0/20."
  dest_range  = "10.178.0.0/20"
  name        = "default-route-250b9edb17f47065"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-2678f439613be14e" {
  description = "Default local route to the subnetwork 10.152.0.0/20."
  dest_range  = "10.152.0.0/20"
  name        = "default-route-2678f439613be14e"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-380a0b7762f680b7" {
  description = "Default local route to the subnetwork 10.146.0.0/20."
  dest_range  = "10.146.0.0/20"
  name        = "default-route-380a0b7762f680b7"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-3da37eaf0714e272" {
  description = "Default local route to the subnetwork 10.156.0.0/20."
  dest_range  = "10.156.0.0/20"
  name        = "default-route-3da37eaf0714e272"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-4779c5a2da5bf871" {
  description = "Default local route to the subnetwork 10.174.0.0/20."
  dest_range  = "10.174.0.0/20"
  name        = "default-route-4779c5a2da5bf871"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-4a334d18de173392" {
  description = "Default local route to the subnetwork 10.0.0.0/22."
  dest_range  = "10.0.0.0/22"
  name        = "default-route-4a334d18de173392"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-4edfc8efd31cc4a1" {
  description = "Default local route to the subnetwork 10.4.0.0/14."
  dest_range  = "10.4.0.0/14"
  name        = "default-route-4edfc8efd31cc4a1"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-60038397f9cf13cf" {
  description = "Default local route to the subnetwork 10.164.0.0/20."
  dest_range  = "10.164.0.0/20"
  name        = "default-route-60038397f9cf13cf"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-6ab60910b5603216" {
  description = "Default local route to the subnetwork 10.168.0.0/20."
  dest_range  = "10.168.0.0/20"
  name        = "default-route-6ab60910b5603216"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-6f80d4603b3918a7" {
  description = "Default local route to the subnetwork 10.158.0.0/20."
  dest_range  = "10.158.0.0/20"
  name        = "default-route-6f80d4603b3918a7"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-7e2aec87838d0402" {
  description = "Default local route to the subnetwork 10.162.0.0/20."
  dest_range  = "10.162.0.0/20"
  name        = "default-route-7e2aec87838d0402"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-9a02d7d77cf89598" {
  description = "Default local route to the subnetwork 10.180.0.0/20."
  dest_range  = "10.180.0.0/20"
  name        = "default-route-9a02d7d77cf89598"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-a80a5e596afb076e" {
  description = "Default local route to the subnetwork 10.142.0.0/20."
  dest_range  = "10.142.0.0/20"
  name        = "default-route-a80a5e596afb076e"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-ac6a0a81ebf3ff0c" {
  description = "Default local route to the subnetwork 10.8.0.0/28."
  dest_range  = "10.8.0.0/28"
  name        = "default-route-ac6a0a81ebf3ff0c"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-adef3cf9980d069b" {
  description = "Default local route to the subnetwork 10.170.0.0/20."
  dest_range  = "10.170.0.0/20"
  name        = "default-route-adef3cf9980d069b"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-af5b0052bc667aff" {
  description = "Default local route to the subnetwork 10.166.0.0/20."
  dest_range  = "10.166.0.0/20"
  name        = "default-route-af5b0052bc667aff"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-b23654846aea41c8" {
  description = "Default local route to the subnetwork 10.150.0.0/20."
  dest_range  = "10.150.0.0/20"
  name        = "default-route-b23654846aea41c8"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-be6321a879d7d224" {
  description = "Default local route to the subnetwork 10.184.0.0/20."
  dest_range  = "10.184.0.0/20"
  name        = "default-route-be6321a879d7d224"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-c81f0276fcb776c5" {
  description      = "Default route to the Internet."
  dest_range       = "0.0.0.0/0"
  name             = "default-route-c81f0276fcb776c5"
  network          = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  next_hop_gateway = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/gateways/default-internet-gateway"
  priority         = "1000"
  project          = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-c993042cddb3450b" {
  description = "Default local route to the subnetwork 10.192.0.0/20."
  dest_range  = "10.192.0.0/20"
  name        = "default-route-c993042cddb3450b"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-cbf11d7aa86c5edb" {
  description = "Default local route to the subnetwork 10.172.0.0/20."
  dest_range  = "10.172.0.0/20"
  name        = "default-route-cbf11d7aa86c5edb"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-d531964651c14bf3" {
  description = "Default local route to the subnetwork 10.182.0.0/20."
  dest_range  = "10.182.0.0/20"
  name        = "default-route-d531964651c14bf3"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-dad2e429991ca77b" {
  description = "Default local route to the subnetwork 10.0.16.0/20."
  dest_range  = "10.0.16.0/20"
  name        = "default-route-dad2e429991ca77b"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-ea1a45d1d3d49937" {
  description = "Default local route to the subnetwork 10.186.0.0/20."
  dest_range  = "10.186.0.0/20"
  name        = "default-route-ea1a45d1d3d49937"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-f5a582435bca5e5d" {
  description = "Default local route to the subnetwork 10.128.0.0/20."
  dest_range  = "10.128.0.0/20"
  name        = "default-route-f5a582435bca5e5d"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--default-002D-route-002D-facab3644eb8c363" {
  description = "Default local route to the subnetwork 10.154.0.0/20."
  dest_range  = "10.154.0.0/20"
  name        = "default-route-facab3644eb8c363"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}

resource "google_compute_route" "tfer--peering-002D-route-002D-574c42136428394d" {
  description = "Auto generated route via peering [cloudsql-mysql-googleapis-com]."
  dest_range  = "10.122.144.0/24"
  name        = "peering-route-574c42136428394d"
  network     = "${data.terraform_remote_state.networks.outputs.google_compute_network_tfer--default_self_link}"
  priority    = "0"
  project     = "starmap-251322"
}
