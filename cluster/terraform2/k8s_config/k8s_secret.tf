resource "kubernetes_secret" "db_secrets" {
  metadata {
    name      = "db-secrets"
    namespace = "starmap"
  }

  data = {
    DJ_HOST = var.db_host
    DJ_USER = var.db_user
    DJ_PASS = var.db_pass
  }
}
