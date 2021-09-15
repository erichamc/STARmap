output "db_instance_name" {
  value = google_sql_database_instance.starmap_db_instance.name
}

output "db_instance_private_ip" {
  value = google_sql_database_instance.starmap_db_instance.private_ip_address
}

output "db_instance_public_ip" {
  value = google_sql_database_instance.starmap_db_instance.public_ip_address
}

output "db_user_name" {
  value = google_sql_user.dj_user.name
}

output "db_user_password" {
  value     = google_sql_user.dj_user.password
  sensitive = true
}
