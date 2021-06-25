resource "google_dns_managed_zone" "dns_zone" {
  name        = "viewer-${var.project}"
  dns_name    = "${var.domain}."
  description = "Viewer DNS zone for project ${var.project} on ${var.domain}"
}
