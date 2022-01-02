resource "kubernetes_deployment" "runner" {

  # Depends on the helm release.  If this is updated before the helm release,
  # it may launch new dask clusters using older containers from the older
  # helm release configuration.
  depends_on = [helm_release.daskhub]

  for_each = var.runner_specs

  metadata {
    name      = "runner-${each.key}"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    labels    = { app = "runner-${each.key}" }
    annotations = {
      "cloud.google.com/neg" = jsonencode({ ingress = true })
    }
  }
  spec {
    replicas = each.value["replicas"]
    selector {
      match_labels = { app = "runner-${each.key}" }
    }
    template {
      metadata {
        labels = { app = "runner-${each.key}" }
      }
      spec {
        container {
          name              = "runner"
          image             = "gcr.io/starmap-251322/starmap_worker:${var.starmap_image_tag}"
          image_pull_policy = "Always"

          command = ["starmap_runner.py"]
          args    = ["--cluster", each.key]

          resources {
            limits = {
              cpu    = "1"
              memory = each.value["memory"]
            }
            requests = {
              cpu    = "1"
              memory = each.value["memory"]
            }
          }

          # TODO: This cannot be part of env_from (below) because the
          # variable name is different than the key name.  We should unify
          # these names in the code where this variable is implicitly used,
          # and have the code always use WORKER_TOKEN.
          env {
            name = "JUPYTERHUB_API_TOKEN"
            value_from {
              secret_key_ref {
                key      = "WORKER_TOKEN"
                name     = "common-secrets"
                optional = "false"
              }
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_gateway_config.metadata.0.name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_cluster_config.metadata.0.name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.output_directory_config.metadata.0.name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.aws_secrets.metadata.0.name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.db_secrets.metadata.0.name
              optional = false
            }
          }
        }
      }
    }
  }
  timeouts {
    create = "20m"
    update = "20m"
    delete = "10m"
  }
}

resource "kubernetes_deployment" "frontend" {
  metadata {
    name      = "frontend"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    labels    = { app = "frontend" }
  }
  spec {
    selector {
      match_labels = { app = "frontend" }
    }
    template {
      metadata {
        labels = { app = "frontend" }
      }
      spec {
        container {
          name              = "frontend"
          image             = "gcr.io/starmap-251322/starmap_frontend:${var.starmap_image_tag}"
          image_pull_policy = "Always"

          resources {
            limits = {
              cpu    = "800m"
              memory = "5Gi"
            }
            requests = {
              cpu    = "800m"
              memory = "5Gi"
            }
          }

          port {
            name           = "http"
            container_port = "80"
          }
          liveness_probe {
            http_get {
              port = "http"
              path = "/"
            }
          }
          readiness_probe {
            http_get {
              port = "http"
              path = "/"
            }
          }

          # TODO: This cannot be part of env_from (below) because the
          # variable name is different than the key name.  We should unify
          # these names in the code where this variable is implicitly used,
          # and have the code always use WORKER_TOKEN.
          env {
            name = "JUPYTERHUB_API_TOKEN"
            value_from {
              secret_key_ref {
                key      = "WORKER_TOKEN"
                name     = "common-secrets"
                optional = "false"
              }
            }
          }
          env {
            name  = "FRONTEND_USERS"
            value = join(",", concat(var.allowed_users, var.admin_users))
          }
          env {
            name  = "STARMAP_NGAUTH_SERVER"
            value = "https://${var.project}.appspot.com"

          }
          env {
            name  = "STARMAP_VIEWER"
            value = "https://${var.dns_viewer}"
          }
          env {
            name  = "DASK_GATEWAY_SERVICES"
            value = "https://${var.dns_jhub}/services/dask-gateway"
          }

          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_gateway_config.metadata.0.name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_cluster_config.metadata.0.name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.output_directory_config.metadata.0.name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.frontend_secrets.metadata.0.name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.db_secrets.metadata.0.name
              optional = false
            }
          }
        }
      }
    }
  }
}

resource "kubernetes_deployment" "igneous" {
  metadata {
    name      = "igneous"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    labels    = { app = "igneous" }
  }
  spec {
    selector {
      match_labels = { app = "igneous" }
    }
    template {
      metadata {
        labels = { app = "igneous" }
      }
      spec {
        container {
          name              = "igneous"
          image             = "seunglab/igneous@sha256:30325f5a8be310d91cbb5a4ebddad527b5557b92e1eb8c9eb7eef4a7f0a4ed55"
          image_pull_policy = "Always"
          command           = ["python"]
          args              = ["/igneous/igneous/task_execution.py", "-p", "0"]

          resources {
            limits = {
              cpu    = "7.3"
              memory = "45G"
            }
            requests = {
              cpu    = "7.3"
              memory = "45G"
            }
          }

          volume_mount {
            mount_path = "/tmp"
            name       = "tmp"
            read_only  = "false"
          }
          volume_mount {
            mount_path = "/dev/shm"
            name       = "dshm"
            read_only  = "false"
          }

          env_from {
            secret_ref {
              name     = kubernetes_secret.aws_secrets.metadata.0.name
              optional = false
            }
          }
        }

        volume {
          name = "tmp"
          empty_dir {
            medium = "Memory"
          }
        }
        volume {
          name = "dshm"
          empty_dir {
            medium = "Memory"
          }
        }

        toleration {
          effect   = "NoSchedule"
          key      = "cloud.google.com/gke-preemptible"
          operator = "Equal"
          value    = "true"
        }

        toleration {
          effect   = "NoSchedule"
          key      = "starmap.org/dedicated"
          operator = "Equal"
          value    = "igneous"
        }

        affinity {
          node_affinity {
            required_during_scheduling_ignored_during_execution {
              node_selector_term {
                match_expressions {
                  key      = "cloud.google.com/gke-preemptible"
                  operator = "Exists"
                }
                match_expressions {
                  key      = "starmap.org/node-purpose"
                  operator = "In"
                  values   = ["igneous"]
                }
              }
            }
          }
        }
      }
    }
  }
}
