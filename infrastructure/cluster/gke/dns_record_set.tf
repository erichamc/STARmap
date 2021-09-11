resource "google_dns_record_set" "jhub" {
  managed_zone = var.dns_zone_name
  name         = "jhub.${var.cluster_name}.${var.dns_zone_dns_name}"
  type         = "A"
  rrdatas      = [google_compute_address.jhub.address]
  ttl          = 300
}

resource "google_dns_record_set" "frontend" {
  managed_zone = var.dns_zone_name
  name         = "data.${var.cluster_name}.${var.dns_zone_dns_name}"
  type         = "A"
  rrdatas      = [google_compute_global_address.frontend.address]
  ttl          = 300
}

resource "google_dns_record_set" "viewer" {
  managed_zone = var.dns_zone_name
  name         = "viewer.${var.cluster_name}.${var.dns_zone_dns_name}"
  type         = "CNAME"
  rrdatas      = ["ghs.googlehosted.com."]
  ttl          = 300
}
