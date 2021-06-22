locals {
  db_name = data.terraform_remote_state.gke_cluster.outputs.google_sql_database_instance_starmap_db_instance_name
}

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
    DJ_HOST    = data.terraform_remote_state.gke_cluster.outputs.google_sql_database_instance_starmap_db_instance_private_ip_address
    DJ_USER    = data.terraform_remote_state.gke_cluster.outputs.google_sql_user_dj_user_name
    DJ_PASS    = data.terraform_remote_state.gke_cluster.outputs.google_sql_user_dj_user_password
    STARMAP_DB = local.db_name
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
