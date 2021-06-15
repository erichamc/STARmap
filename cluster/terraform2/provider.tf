provider "google" {
  project = var.project
}

terraform {
  required_providers {
    google = {
      version = "~> 3.70.0"
    }
  }
}
