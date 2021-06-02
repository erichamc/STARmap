data "terraform_remote_state" "instanceTemplates" {
  backend = "local"

  config = {
    path = "../../terraform/instanceTemplates/terraform.tfstate"
  }
}
