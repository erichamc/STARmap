terraform {
  required_version = ">= 0.13, <=1.0.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 3.70.0"
    }
  }
}

provider "google" {
  project = var.project
  region  = var.cluster_region
  zone    = var.cluster_zone
}

provider "aws" {
  region     = var.aws_region
  access_key = var.aws_access_key_id
  secret_key = var.aws_secret_access_key
}
