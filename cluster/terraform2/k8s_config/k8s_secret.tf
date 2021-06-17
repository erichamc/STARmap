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

resource "kubernetes_secret" "aws_secrets" {
  metadata {
    name      = "aws-secrets"
    namespace = "starmap"
  }

  data = {
    AWS_ACCESS_KEY_ID     = var.aws_access_key_id
    AWS_SECRET_ACCESS_KEY = var.aws_secret_access_key
    SQS_REGION_NAME       = var.sqs_region_name
    SQS_URL               = var.sqs_url
  }
}

resource "kubernetes_secret" "frontend_secrets" {
  metadata {
    name      = "frontend-secrets"
    namespace = "starmap"
  }

  data = {
    SECRET_KEY             = var.frontend_secret_key
    FRONTEND_CLIENT_ID     = var.frontend_client_id
    FRONTEND_CLIENT_SECRET = var.frontend_client_secret
  }
}

resource "kubernetes_secret" "common_secrets" {
  metadata {
    name      = "common-secrets"
    namespace = "starmap"
  }

  data = {
    WORKER_TOKEN = var.worker_token
  }
}
