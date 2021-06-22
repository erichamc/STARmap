module "aws_secrets" {
  source    = "./updating_secret"
  name      = "aws-secrets"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    AWS_ACCESS_KEY_ID     = var.aws_access_key_id
    AWS_SECRET_ACCESS_KEY = var.aws_secret_access_key
    SQS_REGION_NAME       = var.sqs_region_name
    SQS_URL               = var.sqs_url
    QUEUE_TYPE            = "aws"
    LEASE_SECONDS         = 3600
  }
}

module "common_secrets" {
  source    = "./updating_secret"
  name      = "common-secrets"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    WORKER_TOKEN = var.worker_token
  }
}

module "db_secrets" {
  source    = "./updating_secret"
  name      = "db-secrets"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    DJ_HOST    = local.db_ip_address
    DJ_USER    = google_sql_user.dj_user.name
    DJ_PASS    = google_sql_user.dj_user.password
    STARMAP_DB = google_sql_database.starmap_db.name
  }
}

module "frontend_secrets" {
  source    = "./updating_secret"
  name      = "frontend-secrets"
  namespace = kubernetes_namespace.starmap.metadata[0].name
  data = {
    FRONTEND_CLIENT_ID     = var.frontend_client_id
    FRONTEND_CLIENT_SECRET = var.frontend_client_secret
    SECRET_KEY             = var.frontend_secret_key
  }
}
