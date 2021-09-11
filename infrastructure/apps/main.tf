module "prod_k8s" {
  source = "./k8s"

  runner_replicas       = var.runner_replicas
  aws_region            = var.aws_region
  aws_access_key_id     = var.aws_access_key_id
  aws_secret_access_key = var.aws_secret_access_key
  google_client_id      = var.google_client_id
  google_client_secret  = var.google_client_secret

  project           = local.project
  cluster_name      = local.cluster_name
  starmap_image_tag = local.starmap_image_tag
  admin_users       = local.admin_users
  allowed_users     = local.allowed_users

  gcs_bucket_processing    = local.gcs_bucket_processing
  gcs_bucket_viewer        = local.gcs_bucket_viewer
  dns_viewer               = local.dns_viewer
  dns_jhub                 = local.dns_jhub
  jhub_address             = local.jhub_address
  frontend_address_name    = local.frontend_address_name
  ssl_certificate_frontend = local.ssl_certificate_frontend

  db_instance_name       = local.db_instance_name
  db_instance_private_ip = local.db_instance_private_ip
  db_user_name           = local.db_user_name
  db_user_password       = local.db_user_password

  gcs_readonly_private_key = local.gcs_readonly_private_key
}

module "prod_cloud_run" {
  source = "./cloud_run"

  project           = local.project
  cluster_name      = local.cluster_name
  cluster_region    = local.cluster_region
  starmap_image_tag = local.starmap_image_tag
  dns_viewer        = local.dns_viewer
}
