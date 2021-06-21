resource "kubernetes_service" "frontend" {
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }

  spec {
    external_traffic_policy = "Cluster"
    load_balancer_ip        = data.terraform_remote_state.gke_cluster.outputs.google_compute_address_frontend_address

    port {
      port        = "80"
      target_port = "http"
    }

    selector = {
      app = kubernetes_deployment.frontend.metadata.0.labels.app
    }

    type = "LoadBalancer"
  }
}
