module "starmap_20210619" {
  source = "./cluster"

  project        = var.project
  cluster_name   = var.cluster_name
  cluster_region = var.cluster_region
  cluster_zone   = var.cluster_zone

  gpu_node_zones         = var.gpu_node_zones
  db_authorized_networks = var.db_authorized_networks

  starmap_image_tag = var.starmap_image_tag
  runner_replicas   = var.runner_replicas
  db_pass           = var.db_pass
  prod_bucket       = var.prod_bucket
  allowed_users     = var.allowed_users
  admin_users       = var.admin_users

  aws_region            = var.aws_region
  aws_access_key_id     = var.aws_access_key_id
  aws_secret_access_key = var.aws_secret_access_key

  google_client_id     = var.google_client_id
  google_client_secret = var.google_client_secret

  dns_zone_name     = google_dns_managed_zone.dns_zone.name
  dns_zone_dns_name = google_dns_managed_zone.dns_zone.dns_name
}
