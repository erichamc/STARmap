locals {
  managed_zone = data.terraform_remote_state.gcp_global.outputs.google_dns_managed_zone_viewer_name
  dns_name     = data.terraform_remote_state.gcp_global.outputs.google_dns_managed_zone_viewer_dns_name
}

resource "google_dns_record_set" "jhub" {
  managed_zone = local.managed_zone
  name         = "jhub.${var.cluster_name}.${local.dns_name}"
  type         = "A"
  rrdatas      = [google_compute_address.jhub.address]
  ttl          = 300
}

resource "google_dns_record_set" "frontend" {
  managed_zone = local.managed_zone
  name         = "data.${var.cluster_name}.${local.dns_name}"
  type         = "A"
  rrdatas      = [google_compute_address.frontend.address]
  ttl          = 300
}
