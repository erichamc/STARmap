terraform {
  # May become incompatible with later versions, since it depends on the deprecated
  # ability to configure providers within child modules.
  required_version = ">= 0.13"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 3.0"
    }
    google = {
      source  = "hashicorp/google"
      version = ">= 3.70.0"
    }
    http = {
      source  = "hashicorp/http"
      version = ">= 2.1.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = ">= 2.2.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = ">= 2.4.1"
    }
    kubectl = {
      source  = "gavinbunney/kubectl"
      version = ">= 1.11.3"
    }
    random = {
      source  = "hashicorp/random"
      version = ">= 3.1.0"
    }
  }
  backend "gcs" {
    bucket = "starmap-terraform"
    prefix = "tfstate/apps"
  }
}

data "google_client_config" "default" {}

data "google_container_cluster" "gke_cluster" {
  name     = local.cluster_name
  location = local.cluster_location
}

provider "google" {
  project = local.project
  region  = local.cluster_region
  zone    = local.cluster_zone
}

provider "aws" {
  region     = var.aws_region
  access_key = var.aws_access_key_id
  secret_key = var.aws_secret_access_key
}

provider "kubernetes" {
  host  = "https://${data.google_container_cluster.gke_cluster.endpoint}"
  token = data.google_client_config.default.access_token
  cluster_ca_certificate = base64decode(
    data.google_container_cluster.gke_cluster.master_auth[0].cluster_ca_certificate,
  )
}

provider "kubectl" {
  host  = "https://${data.google_container_cluster.gke_cluster.endpoint}"
  token = data.google_client_config.default.access_token
  cluster_ca_certificate = base64decode(
    data.google_container_cluster.gke_cluster.master_auth[0].cluster_ca_certificate,
  )
  load_config_file = false
}

provider "helm" {
  kubernetes {
    host  = "https://${data.google_container_cluster.gke_cluster.endpoint}"
    token = data.google_client_config.default.access_token
    cluster_ca_certificate = base64decode(
      data.google_container_cluster.gke_cluster.master_auth[0].cluster_ca_certificate,
    )
  }
  experiments {
    # Experimental setting "manifest" to diff the underlying helm charts.
    # https://github.com/hashicorp/terraform-provider-helm/pull/702
    # Turned off due to recent bug:
    # https://github.com/hashicorp/terraform-provider-helm/issues/752
    manifest = false
  }
}
