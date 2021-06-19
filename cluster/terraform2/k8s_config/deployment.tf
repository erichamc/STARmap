locals {
  runner_settings = var.runners_enabled ? {
    "local" : { replicas = 4 },
    "cpu-1-6" : { replicas = 4 },
    "cpu-1-24" : { replicas = 2 },
    "cpu-1-45" : { replicas = 2 },
    "gpu-20" : { replicas = 2 },
    "gpu-40" : { replicas = 2 },
    "mxnet-40" : { replicas = 2 },
    "stitch" : { replicas = 6 },
  } : {}
}

resource "kubernetes_deployment" "runner" {
  for_each = local.runner_settings

  metadata {
    name      = "runner-${each.key}"
    namespace = kubernetes_namespace.starmap.metadata[0].name
    labels    = { app = "runner-${each.key}" }
  }
  spec {
    replicas = each.value.replicas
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
              memory = "10Gi"
            }
            requests = {
              cpu    = "1"
              memory = "10Gi"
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
                name     = kubernetes_secret.common_secrets.metadata[0].name
                optional = "false"
              }
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_gateway_config.metadata[0].name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_cluster_config.metadata[0].name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.output_directory_config.metadata[0].name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.aws_secrets.metadata[0].name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.db_secrets.metadata[0].name
              optional = false
            }
          }
        }
        affinity {
          node_affinity {
            required_during_scheduling_ignored_during_execution {
              node_selector_term {
                match_expressions {
                  key      = "cloud.google.com/gke-preemptible"
                  operator = "DoesNotExist"
                }
              }
            }
          }
        }
      }
    }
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
                name     = kubernetes_secret.common_secrets.metadata[0].name
                optional = "false"
              }
            }
          }
          env {
            name  = "STARMAP_NGAUTH_SERVER"
            value = var.ngauth_server
          }
          env {
            name  = "STARMAP_VIEWER"
            value = "https://${data.terraform_remote_state.gcp_global.outputs.google_cloud_run_domain_mapping_viewer_name}"
          }

          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_gateway_config.metadata[0].name
              optional = false
            }
          }
          env_from {
            config_map_ref {
              name     = kubernetes_config_map.dask_cluster_config.metadata[0].name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.frontend_secrets.metadata[0].name
              optional = false
            }
          }
          env_from {
            secret_ref {
              name     = kubernetes_secret.db_secrets.metadata[0].name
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
          image             = "seunglab/igneous@${var.igneous_dockerhub_tag}"
          image_pull_policy = "Always"
          command           = ["python"]
          args              = ["/igneous/igneous/task_execution.py", "-p", "0"]

          resources {
            limits = {
              cpu    = "15500m"
              memory = "55G"
            }
            requests = {
              cpu    = "15500m"
              memory = "55G"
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
              name     = kubernetes_secret.aws_secrets.metadata[0].name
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
          key      = "starmap.org/role"
          operator = "Equal"
          value    = "igneous"
        }

        affinity {
          node_affinity {
            required_during_scheduling_ignored_during_execution {
              node_selector_term {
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
