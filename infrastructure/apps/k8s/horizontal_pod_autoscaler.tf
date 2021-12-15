resource "kubernetes_horizontal_pod_autoscaler" "igneous" {
  metadata {
    name      = "igneous"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }

  spec {
    max_replicas = "200"
    min_replicas = "1"

    scale_target_ref {
      api_version = "apps/v1"
      kind        = "Deployment"
      name        = kubernetes_deployment.igneous.metadata[0].name
    }

    metric {
      type = "Resource"
      resource {
        name = "cpu"
        target {
          type                = "Utilization"
          average_utilization = 70
        }
      }
    }

    behavior {
      scale_down {
        select_policy                = "Max"
        stabilization_window_seconds = 120

        policy {
          period_seconds = 15
          type           = "Percent"
          value          = 100
        }
      }

      scale_up {
        select_policy                = "Max"
        stabilization_window_seconds = 0

        policy {
          period_seconds = 15
          type           = "Pods"
          value          = 4
        }
        policy {
          period_seconds = 15
          type           = "Percent"
          value          = 100
        }
      }
    }


  }
}
