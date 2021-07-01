resource "kubernetes_ingress" "frontend" {
  wait_for_load_balancer = true
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    annotations = {
      "kubernetes.io/ingress.global-static-ip-name" : google_compute_global_address.frontend.name
      "ingress.gcp.kubernetes.io/pre-shared-cert" : google_compute_managed_ssl_certificate.frontend.name
      "kubernetes.io/ingress.allow-http" : "false"
    }
  }
  spec {
    backend {
      service_name = kubernetes_service.frontend.metadata.0.name
      service_port = kubernetes_service.frontend.spec.0.port.0.port
    }
  }
}
