terraform {
  required_version = ">= 0.13"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 3.70.0"
    }
    random = {
      source  = "hashicorp/random"
      version = ">= 3.1.0"
    }
  }
  backend "gcs" {
    bucket = "starmap-terraform"
    prefix = "tfstate/cluster"
  }
}

provider "google" {
  project = var.project
  region  = var.cluster_region
  zone    = var.cluster_zone
}

provider "google-beta" {
  project = var.project
  region  = var.cluster_region
  zone    = var.cluster_zone
}
