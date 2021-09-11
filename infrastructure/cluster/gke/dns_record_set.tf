resource "google_dns_record_set" "jhub" {
  managed_zone = var.managed_zone
  name         = "jhub.${var.cluster_name}.${var.dns_name}"
  type         = "A"
  rrdatas      = [google_compute_address.jhub.address]
  ttl          = 300
}

resource "google_dns_record_set" "frontend" {
  managed_zone = var.managed_zone
  name         = "data.${var.cluster_name}.${var.dns_name}"
  type         = "A"
  rrdatas      = [google_compute_global_address.frontend.address]
  ttl          = 300
}

resource "google_dns_record_set" "viewer" {
  managed_zone = var.managed_zone
  name         = "viewer.${var.cluster_name}.${var.dns_name}"
  type         = "CNAME"
  rrdatas      = ["ghs.googlehosted.com."]
  ttl          = 300
}
