module "gke" {
  source = "./gke"

  project = var.project

  cluster_name   = var.cluster_name
  cluster_region = var.cluster_region
  cluster_zone   = var.cluster_zone

  gpu_node_zones         = var.gpu_node_zones
  db_authorized_networks = var.db_authorized_networks
}

module "apps" {
  source = "./apps"

  project        = var.project
  cluster_name   = var.cluster_name
  cluster_region = var.cluster_region

  dns_zone_name     = var.dns_zone_name
  dns_zone_dns_name = var.dns_zone_dns_name

  starmap_image_tag = var.starmap_image_tag
  runner_replicas   = var.runner_replicas
  db_pass           = var.db_pass
  prod_bucket       = var.prod_bucket
  allowed_users     = var.allowed_users
  admin_users       = var.admin_users

  aws_access_key_id     = var.aws_access_key_id
  aws_secret_access_key = var.aws_secret_access_key

  google_client_id     = var.google_client_id
  google_client_secret = var.google_client_secret

  # For simplicity, we make the db name the same as the instance name.
  db_instance   = module.gke.google_sql_database_instance_starmap_db_instance_name
  db_name       = module.gke.google_sql_database_instance_starmap_db_instance_name
  db_ip_address = module.gke.google_sql_database_instance_starmap_db_instance_private_ip_address

  cluster_endpoint    = module.gke.google_container_cluster_starmap_cluster_endpoint
  cluster_certificate = module.gke.google_container_cluster_starmap_cluster_certificate
}
