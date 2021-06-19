resource "random_password" "dj_pass" {
  length           = 16
  special          = true
  override_special = "_%@"
}

resource "google_sql_user" "dj_user" {
  instance = google_sql_database_instance.starmap_db_instance.name
  name     = var.db_user
  host     = "%"
  password = var.db_pass != null ? var.db_pass : random_password.dj_pass.result
}
