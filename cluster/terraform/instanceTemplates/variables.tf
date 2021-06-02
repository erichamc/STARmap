data "terraform_remote_state" "networks" {
  backend = "local"

  config = {
    path = "../../terraform/networks/terraform.tfstate"
  }
}

data "terraform_remote_state" "subnetworks" {
  backend = "local"

  config = {
    path = "../../terraform/subnetworks/terraform.tfstate"
  }
}
