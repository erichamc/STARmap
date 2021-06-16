resource "google_sql_database" "prod_starmap" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = google_sql_database_instance.starmap_db_instance.id
  name      = "prod_starmap"
}
