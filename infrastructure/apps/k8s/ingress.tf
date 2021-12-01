resource "kubernetes_ingress_v1" "frontend" {
  wait_for_load_balancer = true
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    annotations = {
      "kubernetes.io/ingress.global-static-ip-name" : var.frontend_address_name
      "ingress.gcp.kubernetes.io/pre-shared-cert" : var.ssl_certificate_frontend
      "kubernetes.io/ingress.allow-http" : "false"
    }
  }
  spec {
    default_backend {
      service {
        name = kubernetes_service.frontend.metadata.0.name
        port {
          number = kubernetes_service.frontend.spec.0.port.0.port
        }
      }
    }
  }
}
