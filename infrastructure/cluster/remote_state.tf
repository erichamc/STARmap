data "terraform_remote_state" "global" {
  backend = "local"
  config = {
    path = "../global/terraform.tfstate"
  }
}

locals {
  project      = data.terraform_remote_state.global.outputs.project
  managed_zone = data.terraform_remote_state.global.outputs.google_dns_managed_zone_dns_zone_name
  dns_name     = data.terraform_remote_state.global.outputs.google_dns_managed_zone_dns_zone_dns_name
}
