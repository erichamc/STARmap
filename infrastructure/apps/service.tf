resource "kubernetes_service" "runner" {
  for_each = var.runner_replicas

  metadata {
    name      = "runner-${each.key}"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  spec {
    cluster_ip = "None"
    selector = {
      app = "runner-${each.key}"
    }
  }
}

resource "kubernetes_service" "frontend" {
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }

  spec {
    external_traffic_policy = "Cluster"
    load_balancer_ip        = google_compute_address.frontend.address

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
