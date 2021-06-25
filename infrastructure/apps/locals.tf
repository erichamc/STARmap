locals {
  project        = data.terraform_remote_state.cluster.outputs.project
  cluster_name   = data.terraform_remote_state.cluster.outputs.cluster_name
  cluster_region = data.terraform_remote_state.cluster.outputs.cluster_region

  # For simplicity, we make the db name the same as the instance name.
  db_instance   = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
  db_name       = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
  db_ip_address = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_private_ip_address
}
