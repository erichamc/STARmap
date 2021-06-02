data "terraform_remote_state" "targetHttpProxies" {
  backend = "local"

  config = {
    path = "../../terraform/targetHttpProxies/terraform.tfstate"
  }
}

data "terraform_remote_state" "targetHttpsProxies" {
  backend = "local"

  config = {
    path = "../../terraform/targetHttpsProxies/terraform.tfstate"
  }
}

data "terraform_remote_state" "targetSslProxies" {
  backend = "local"

  config = {
    path = "../../terraform/targetSslProxies/terraform.tfstate"
  }
}
