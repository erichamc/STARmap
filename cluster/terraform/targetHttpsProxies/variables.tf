data "terraform_remote_state" "urlMaps" {
  backend = "local"

  config = {
    path = "../../terraform/urlMaps/terraform.tfstate"
  }
}
