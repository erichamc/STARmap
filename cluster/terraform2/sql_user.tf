resource "google_sql_user" "db_user" {
  instance = google_sql_database_instance.starmap_db_instance.name
  name     = var.db_user
  password = var.db_pass
}
