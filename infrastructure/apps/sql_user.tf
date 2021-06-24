resource "random_password" "dj_pass" {
  length           = 16
  special          = true
  override_special = "_%@"
}

resource "google_sql_user" "dj_user" {
  instance = data.terraform_remote_state.cluster.outputs.google_sql_database_instance_starmap_db_instance_name
  name     = var.db_user
  host     = "%"
  password = var.db_pass != null ? var.db_pass : random_password.dj_pass.result
}
