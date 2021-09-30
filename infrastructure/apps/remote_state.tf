data "terraform_remote_state" "cluster" {
  backend = "gcs"
  config = {
    bucket = "starmap-terraform"
    prefix = "tfstate/cluster"
  }
}

locals {
  project = data.terraform_remote_state.cluster.outputs.project

  cluster_name   = data.terraform_remote_state.cluster.outputs.cluster_name
  cluster_region = data.terraform_remote_state.cluster.outputs.cluster_region
  cluster_zone   = data.terraform_remote_state.cluster.outputs.cluster_zone
  network_name   = data.terraform_remote_state.cluster.outputs.network_name

  admin_users   = data.terraform_remote_state.cluster.outputs.admin_users
  allowed_users = data.terraform_remote_state.cluster.outputs.allowed_users

  gcs_bucket_data       = data.terraform_remote_state.cluster.outputs.gcs_bucket_data
  gcs_bucket_processing = data.terraform_remote_state.cluster.outputs.gcs_bucket_processing
  gcs_bucket_viewer     = data.terraform_remote_state.cluster.outputs.gcs_bucket_viewer

  dns_jhub   = data.terraform_remote_state.cluster.outputs.dns_jhub
  dns_viewer = data.terraform_remote_state.cluster.outputs.dns_viewer

  jhub_address          = data.terraform_remote_state.cluster.outputs.jhub_address
  frontend_address_name = data.terraform_remote_state.cluster.outputs.frontend_address_name

  ssl_certificate_frontend = data.terraform_remote_state.cluster.outputs.ssl_certificate_frontend
  cluster_location         = data.terraform_remote_state.cluster.outputs.cluster_location

  db_name                = data.terraform_remote_state.cluster.outputs.db_name
  db_instance_private_ip = data.terraform_remote_state.cluster.outputs.db_instance_private_ip
  db_user_name           = data.terraform_remote_state.cluster.outputs.db_user_name
  db_user_password       = data.terraform_remote_state.cluster.outputs.db_user_password

  gcs_readwrite_private_key = data.terraform_remote_state.cluster.outputs.gcs_readwrite_private_key
  gcs_readonly_private_key  = data.terraform_remote_state.cluster.outputs.gcs_readonly_private_key
  gcs_readonly_email        = data.terraform_remote_state.cluster.outputs.gcs_readonly_email
}
