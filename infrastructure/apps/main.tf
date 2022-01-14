resource "aws_sqs_queue" "igneous_queue" {
  name                       = "starmap-igneous-${local.cluster_name}"
  visibility_timeout_seconds = 120
}

module "prod_k8s" {
  source = "./k8s"

  igneous_sqs_queue_id = aws_sqs_queue.igneous_queue.id

  starmap_image_tag     = var.starmap_image_tag
  runner_specs          = var.runner_specs
  aws_region            = var.aws_region
  aws_access_key_id     = var.aws_access_key_id
  aws_secret_access_key = var.aws_secret_access_key
  google_client_id      = var.google_client_id
  google_client_secret  = var.google_client_secret

  project        = local.project
  cluster_name   = local.cluster_name
  cluster_region = local.cluster_region
  admin_users    = local.admin_users
  allowed_users  = local.allowed_users

  gcs_bucket_processing    = local.gcs_bucket_processing
  gcs_bucket_viewer        = local.gcs_bucket_viewer
  dns_viewer               = local.dns_viewer
  dns_jhub                 = local.dns_jhub
  jhub_address             = local.jhub_address
  frontend_address_name    = local.frontend_address_name
  ssl_certificate_frontend = local.ssl_certificate_frontend

  db_name                = local.db_name
  db_instance_private_ip = local.db_instance_private_ip
  db_user_name           = local.db_user_name
  db_user_password       = local.db_user_password

  gcs_readonly_private_key  = local.gcs_readonly_private_key
  gcs_readwrite_private_key = local.gcs_readwrite_private_key
}

module "prod_cloud_run" {
  source = "./cloud_run"

  starmap_image_tag = var.starmap_image_tag

  project        = local.project
  cluster_name   = local.cluster_name
  cluster_region = local.cluster_region
  dns_viewer     = local.dns_viewer
}

module "prod_cloud_function" {
  source = "./cloud_function"

  cluster_name = local.cluster_name

  gcs_bucket_data       = local.gcs_bucket_data
  gcs_bucket_processing = local.gcs_bucket_processing
  gcs_readonly_email    = local.gcs_readonly_email
  network_name          = local.network_name

  db_name                = local.db_name
  db_instance_private_ip = local.db_instance_private_ip
  db_user_name           = local.db_user_name
  db_user_password       = local.db_user_password

  enable_done_file_monitor = var.enable_done_file_monitor
}
