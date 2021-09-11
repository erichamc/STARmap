module "prod_gke" {
  source = "./gke"

  project                = local.project
  cluster_name           = var.cluster_name
  cluster_region         = var.cluster_region
  cluster_zone           = var.cluster_zone
  gpu_node_zones         = var.gpu_node_zones
  starmap_image_tag      = var.starmap_image_tag
  db_authorized_networks = var.db_authorized_networks
  db_pass                = var.db_pass
  prod_bucket            = var.prod_bucket
  allowed_users          = var.allowed_users
  admin_users            = var.admin_users

  managed_zone = data.terraform_remote_state.global.outputs.google_dns_managed_zone_dns_zone_name
  dns_name     = data.terraform_remote_state.global.outputs.google_dns_managed_zone_dns_zone_dns_name
}
