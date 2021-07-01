resource "google_compute_managed_ssl_certificate" "frontend" {
  name = "frontend-${local.cluster_name}"
  managed {
    domains = [google_dns_record_set.frontend.name]
  }
}
