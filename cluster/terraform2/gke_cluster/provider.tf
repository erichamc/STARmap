terraform {
  required_version = ">= 0.13"
  required_providers {
    google = {
      version = "~> 3.70.0"
    }
  }
}

provider "google" {
  project = var.project
  region  = var.cluster_region
  zone    = var.cluster_zone
}
