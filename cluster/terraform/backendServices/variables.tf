data "terraform_remote_state" "healthChecks" {
  backend = "local"

  config = {
    path = "../../terraform/healthChecks/terraform.tfstate"
  }
}

data "terraform_remote_state" "instanceGroupManagers" {
  backend = "local"

  config = {
    path = "../../terraform/instanceGroupManagers/terraform.tfstate"
  }
}

data "terraform_remote_state" "regionInstanceGroupManagers" {
  backend = "local"

  config = {
    path = "../../terraform/regionInstanceGroupManagers/terraform.tfstate"
  }
}
