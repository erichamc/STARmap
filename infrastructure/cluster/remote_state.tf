data "terraform_remote_state" "global" {
  backend = "local"
  config = {
    path = "../global/terraform.tfstate"
  }
}

locals {
  project           = data.terraform_remote_state.global.outputs.project
  dns_zone_name     = data.terraform_remote_state.global.outputs.dns_zone_name
  dns_zone_dns_name = data.terraform_remote_state.global.outputs.dns_zone_dns_name
}
