# DB name will be the same as the instance name.
resource "google_sql_database" "starmap_db" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
  name      = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
  project   = data.terraform_remote_state.cluster.outputs.project
}
