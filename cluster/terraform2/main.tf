terraform {
  required_version = ">= 0.13"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 3.52"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = ">= 2.0.3"
    }
    kubectl = {
      source  = "gavinbunney/kubectl"
      version = ">= 1.7.1"
    }
    helm = {
      source  = "hashicorp/helm"
      version = ">= 2.1.0"
    }
  }
}

provider "google" {
  project = var.project
  region  = var.cluster_region
  zone    = var.cluster_zone
}

data "google_client_config" "default" {
  depends_on = [module.gke_cluster]
}

# Defer reading the cluster data until the GKE cluster is available.
data "google_container_cluster" "default" {
  name       = var.cluster_name
  depends_on = [module.gke_cluster]
}

provider "kubernetes" {
  host  = "https://${data.google_container_cluster.default.endpoint}"
  token = data.google_client_config.default.access_token
  cluster_ca_certificate = base64decode(
    data.google_container_cluster.default.master_auth[0].cluster_ca_certificate,
  )
}

provider "kubectl" {
  host  = "https://${data.google_container_cluster.default.endpoint}"
  token = data.google_client_config.default.access_token
  cluster_ca_certificate = base64decode(
    data.google_container_cluster.default.master_auth[0].cluster_ca_certificate,
  )
  load_config_file = false
}

provider "helm" {
  kubernetes {
    host  = "https://${data.google_container_cluster.default.endpoint}"
    token = data.google_client_config.default.access_token
    cluster_ca_certificate = base64decode(
      data.google_container_cluster.default.master_auth[0].cluster_ca_certificate,
    )
  }
}

module "gke_cluster" {
  source                 = "./gke_cluster"
  cluster_name           = var.cluster_name
  gpu_node_zones         = var.gpu_node_zones
  db_user                = var.db_user
  db_pass                = var.db_pass
  db_authorized_networks = var.db_authorized_networks
  ngauth_server          = "https://${var.project}.appspot.com"
}

module "k8s_config" {
  depends_on        = [module.gke_cluster]
  source            = "./k8s_config"
  runner_enabled    = var.runner_enabled
  starmap_image_tag = var.starmap_image_tag
  db_host           = module.gke_cluster.google_sql_database_instance_starmap_db_instance_private_ip_address
  db_user           = var.db_user
  db_pass           = var.db_pass
}
