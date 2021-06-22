# The pattern from this comment is used to auto-trigger a deployment update when a secret's
# data is changed.
# https://github.com/hashicorp/terraform-provider-kubernetes/issues/737#issuecomment-617047401

terraform {
  required_version = ">= 0.13"
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = ">= 2.0.3"
    }
  }
}

variable "name" {
  type = string
}

variable "namespace" {
  type = string
}

variable "data" {
  type = map(string)
}

resource "random_id" "name_tail" {
  byte_length = 4
  keepers     = var.data
}

resource "kubernetes_secret" "updating_secret" {
  metadata {
    name      = "${var.name}-${random_id.name_tail.hex}"
    namespace = var.namespace
  }
  data = var.data
}

output "name" {
  value = kubernetes_secret.updating_secret.metadata.0.name
}
