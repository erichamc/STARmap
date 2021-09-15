module "prod_network" {
  source = "./networking"

  cluster_name = var.cluster_name
}

module "prod_db" {
  source = "./cloud_sql"

  network_id = module.prod_network.network_id

  cluster_name           = var.cluster_name
  db_authorized_networks = var.db_authorized_networks
  db_pass                = var.db_pass
}

module "prod_storage" {
  source = "./storage"

  project        = var.project
  cluster_name   = var.cluster_name
  cluster_region = var.cluster_region
  allowed_users  = var.allowed_users
  admin_users    = var.admin_users
  prod_bucket    = var.prod_bucket
}

module "prod_gke" {
  source = "./gke"

  dns_zone_name     = google_dns_managed_zone.dns_zone.name
  dns_zone_dns_name = google_dns_managed_zone.dns_zone.dns_name

  network_id    = module.prod_network.network_id
  subnetwork_id = module.prod_network.subnetwork_id

  cluster_name      = var.cluster_name
  cluster_region    = var.cluster_region
  cluster_zone      = var.cluster_zone
  gpu_node_zones    = var.gpu_node_zones
  starmap_image_tag = var.starmap_image_tag
}
