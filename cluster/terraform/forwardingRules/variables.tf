data "terraform_remote_state" "networks" {
  backend = "local"

  config = {
    path = "../../terraform/networks/terraform.tfstate"
  }
}

data "terraform_remote_state" "regionBackendServices" {
  backend = "local"

  config = {
    path = "../../terraform/regionBackendServices/terraform.tfstate"
  }
}
