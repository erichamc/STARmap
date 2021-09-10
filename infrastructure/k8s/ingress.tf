resource "kubernetes_ingress" "frontend" {
  wait_for_load_balancer = true
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    annotations = {
      "kubernetes.io/ingress.global-static-ip-name" : data.terraform_remote_state.cluster.outputs.google_compute_global_address_frontend_name
      "ingress.gcp.kubernetes.io/pre-shared-cert" : data.terraform_remote_state.cluster.outputs.google_compute_managed_ssl_certificate_frontend_name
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
