data "terraform_remote_state" "networks" {
  backend = "local"

  config = {
    path = "../../terraform/networks/terraform.tfstate"
  }
}
