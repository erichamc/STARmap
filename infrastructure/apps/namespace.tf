resource "kubernetes_namespace" "starmap" {
  metadata {
    name = var.namespace
  }
}
