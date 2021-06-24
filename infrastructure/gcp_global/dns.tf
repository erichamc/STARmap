resource "google_dns_managed_zone" "dns_zone" {
  name        = "viewer-${var.project}"
  dns_name    = "${var.domain}."
  description = "Viewer DNS zone for project ${var.project} on ${var.domain}"
}

# Some old records we still need in place, but should eventually go away.

locals {
  viewer_url = trimsuffix(google_dns_record_set.viewer.name, ".")
}

resource "google_dns_record_set" "viewer" {
  managed_zone = google_dns_managed_zone.dns_zone.name
  name         = "viewer.starmap.${google_dns_managed_zone.dns_zone.dns_name}"
  type         = "CNAME"
  rrdatas      = ["ghs.googlehosted.com."]
  ttl          = 300
}

resource "google_dns_record_set" "jhub" {
  managed_zone = google_dns_managed_zone.dns_zone.name
  name         = "jhub.starmap.${google_dns_managed_zone.dns_zone.dns_name}"
  type         = "A"
  rrdatas      = ["35.224.124.93"]
  ttl          = 300
}

resource "google_dns_record_set" "frontend" {
  managed_zone = google_dns_managed_zone.dns_zone.name
  name         = "starmap.${google_dns_managed_zone.dns_zone.dns_name}"
  type         = "A"
  rrdatas      = ["34.70.1.82"]
  ttl          = 300
}
