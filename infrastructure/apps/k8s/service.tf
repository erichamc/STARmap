resource "kubernetes_service" "frontend" {
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }

  spec {
    type = "NodePort"

    port {
      port        = "60000"
      target_port = "http"
    }

    selector = {
      app = kubernetes_deployment.frontend.metadata.0.labels.app
    }
  }
  lifecycle {
    # GKE adds annotations that confuse terraformer.  We do not use any annotations,
    # so just ignore all annotations.
    # https://github.com/hashicorp/terraform-provider-kubernetes/issues/445
    ignore_changes = [metadata[0].annotations]
  }
}
