data "terraform_remote_state" "backendServices" {
  backend = "local"

  config = {
    path = "../../terraform/backendServices/terraform.tfstate"
  }
}

data "terraform_remote_state" "regionBackendServices" {
  backend = "local"

  config = {
    path = "../../terraform/regionBackendServices/terraform.tfstate"
  }
}
