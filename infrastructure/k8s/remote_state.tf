// Information about underlying GKE cluster
data "terraform_remote_state" "cluster" {
  backend = "local"
  config = {
    path = "../cluster/terraform.tfstate"
  }
}

locals {
  project           = data.terraform_remote_state.cluster.outputs.project
  cluster_name      = data.terraform_remote_state.cluster.outputs.google_container_cluster_starmap_cluster_name
  cluster_region    = data.terraform_remote_state.cluster.outputs.cluster_region
  cluster_zone      = data.terraform_remote_state.cluster.outputs.cluster_zone
  starmap_image_tag = data.terraform_remote_state.cluster.outputs.starmap_image_tag
  admin_users       = data.terraform_remote_state.cluster.outputs.admin_users
  allowed_users     = data.terraform_remote_state.cluster.outputs.allowed_users

  google_storage_bucket_starmap_processing             = data.terraform_remote_state.cluster.outputs.google_storage_bucket_starmap_processing
  google_storage_bucket_starmap_viewer                 = data.terraform_remote_state.cluster.outputs.google_storage_bucket_starmap_viewer
  google_dns_record_set_viewer_name                    = data.terraform_remote_state.cluster.outputs.google_dns_record_set_viewer_name
  google_dns_record_set_jhub_name                      = data.terraform_remote_state.cluster.outputs.google_dns_record_set_jhub_name
  google_compute_address_jhub_address                  = data.terraform_remote_state.cluster.outputs.google_compute_address_jhub_address
  google_compute_global_address_frontend_name          = data.terraform_remote_state.cluster.outputs.google_compute_global_address_frontend_name
  google_compute_managed_ssl_certificate_frontend_name = data.terraform_remote_state.cluster.outputs.google_compute_managed_ssl_certificate_frontend_name
  google_container_cluster_starmap_cluster_name        = data.terraform_remote_state.cluster.outputs.google_container_cluster_starmap_cluster_name
  google_container_cluster_starmap_cluster_location    = data.terraform_remote_state.cluster.outputs.google_container_cluster_starmap_cluster_location

  google_sql_database_instance_starmap_db_instance_name               = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
  google_sql_database_instance_starmap_db_instance_private_ip_address = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_private_ip_address
  google_sql_user_dj_user_name                                        = data.terraform_remote_state.cluster.outputs.google_sql_user_dj_user_name
  google_sql_user_dj_user_password                                    = data.terraform_remote_state.cluster.outputs.google_sql_user_dj_user_password

  kubernetes_secret_gcs_readonly_private_key = data.terraform_remote_state.cluster.outputs.kubernetes_secret_gcs_readonly_private_key
}
