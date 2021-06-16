resource "kubernetes_secret" "db_secrets" {
  metadata {
    name      = "db-secrets"
    namespace = "starmap"
  }

  data = {
    DJ_HOST = google_sql_database_instance.starmap_db_instance.private_ip_address
    DJ_USER = var.db_user
    DJ_PASS = var.db_pass
  }
}
