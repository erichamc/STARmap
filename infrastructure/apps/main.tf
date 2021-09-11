module "prod_k8s" {
  source = "./k8s"

  runner_replicas       = var.runner_replicas
  aws_region            = var.aws_region
  aws_access_key_id     = var.aws_access_key_id
  aws_secret_access_key = var.aws_secret_access_key
  google_client_id      = var.google_client_id
  google_client_secret  = var.google_client_secret

  project           = local.project
  cluster_name      = local.google_container_cluster_starmap_cluster_name
  starmap_image_tag = local.starmap_image_tag
  admin_users       = local.admin_users
  allowed_users     = local.allowed_users

  google_storage_bucket_starmap_processing             = local.google_storage_bucket_starmap_processing
  google_storage_bucket_starmap_viewer                 = local.google_storage_bucket_starmap_viewer
  google_dns_record_set_viewer_name                    = local.google_dns_record_set_viewer_name
  google_dns_record_set_jhub_name                      = local.google_dns_record_set_jhub_name
  google_compute_address_jhub_address                  = local.google_compute_address_jhub_address
  google_compute_global_address_frontend_name          = local.google_compute_global_address_frontend_name
  google_compute_managed_ssl_certificate_frontend_name = local.google_compute_managed_ssl_certificate_frontend_name

  google_sql_database_instance_starmap_db_instance_name               = local.google_sql_database_instance_starmap_db_instance_name
  google_sql_database_instance_starmap_db_instance_private_ip_address = local.google_sql_database_instance_starmap_db_instance_private_ip_address
  google_sql_user_dj_user_name                                        = local.google_sql_user_dj_user_name
  google_sql_user_dj_user_password                                    = local.google_sql_user_dj_user_password

  gcs_readonly_private_key = local.gcs_readonly_private_key
}
