// Global deployment information
data "terraform_remote_state" "gcp_global" {
  backend = "local"
  config = {
    path = "../gcp_global/terraform.tfstate"
  }
}

locals {
  managed_zone = data.terraform_remote_state.gcp_global.outputs.google_dns_managed_zone_dns_zone_name
  dns_name     = data.terraform_remote_state.gcp_global.outputs.google_dns_managed_zone_dns_zone_dns_name
}

resource "google_dns_record_set" "jhub" {
  managed_zone = local.managed_zone
  name         = "jhub.${local.cluster_name}.${local.dns_name}"
  type         = "A"
  rrdatas      = [google_compute_address.jhub.address]
  ttl          = 300
}

resource "google_dns_record_set" "frontend" {
  managed_zone = local.managed_zone
  name         = "data.${local.cluster_name}.${local.dns_name}"
  type         = "A"
  rrdatas      = [google_compute_global_address.frontend.address]
  ttl          = 300
}

resource "google_dns_record_set" "viewer" {
  managed_zone = local.managed_zone
  name         = "viewer.${local.cluster_name}.${local.dns_name}"
  type         = "CNAME"
  rrdatas      = ["ghs.googlehosted.com."]
  ttl          = 300
}
