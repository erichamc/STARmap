data "terraform_remote_state" "backendServices" {
  backend = "local"

  config = {
    path = "../../terraform/backendServices/terraform.tfstate"
  }
}
