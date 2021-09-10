resource "kubernetes_secret" "aws_secrets" {
  metadata {
    name      = "aws-secrets"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    AWS_ACCESS_KEY_ID     = var.aws_access_key_id
    AWS_SECRET_ACCESS_KEY = var.aws_secret_access_key
    SQS_URL               = aws_sqs_queue.igneous_queue.id
    QUEUE_TYPE            = "aws"
    LEASE_SECONDS         = 3600
  }
}

resource "random_password" "worker_token" {
  length           = 64
  lower            = false
  upper            = false
  override_special = "abcdef"
}

resource "kubernetes_secret" "common_secrets" {
  metadata {
    name      = "common-secrets"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    WORKER_TOKEN = random_password.worker_token.result
  }
}

resource "kubernetes_secret" "db_secrets" {
  metadata {
    name      = "db-secrets"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }

  data = {
    STARMAP_DB = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
    DJ_HOST    = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_private_ip_address
    DJ_USER    = data.terraform_remote_state.cluster.outputs.google_sql_user_dj_user_name
    DJ_PASS    = data.terraform_remote_state.cluster.outputs.google_sql_user_dj_user_password
  }
}

resource "random_password" "frontend_secret_key" {
  length           = 64
  lower            = false
  upper            = false
  override_special = "abcdef"
}

locals {
  frontend_secrets = {
    FRONTEND_CLIENT_ID     = var.google_client_id
    FRONTEND_CLIENT_SECRET = var.google_client_secret
    SECRET_KEY             = random_password.frontend_secret_key.result
  }
}

resource "random_id" "frontend_secrets" {
  byte_length = 4
  keepers     = local.frontend_secrets
}
resource "kubernetes_secret" "frontend_secrets" {
  metadata {
    name      = "frontend-secrets-${random_id.frontend_secrets.hex}"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = random_id.frontend_secrets.keepers
}

resource "kubernetes_secret" "gcs_readonly" {
  metadata {
    name      = "gcs-readonly"
    namespace = kubernetes_namespace.starmap.metadata[0].name
  }
  data = {
    "key.json" = base64decode(data.terraform_remote_state.cluster.outputs.kubernetes_secret_gcs_readonly_private_key)
  }
}
