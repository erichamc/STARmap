data "terraform_remote_state" "gcs" {
  backend = "local"

  config = {
    path = "../../terraform/gcs/terraform.tfstate"
  }
}
