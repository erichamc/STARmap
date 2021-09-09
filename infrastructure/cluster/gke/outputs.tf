output "project" {
  value = var.project
}

output "cluster_name" {
  value = var.cluster_name
}

output "cluster_region" {
  value = var.cluster_region
}

output "cluster_zone" {
  value = var.cluster_zone
}

output "google_container_cluster_starmap_cluster_name" {
  value = google_container_cluster.starmap_cluster.name
}

output "google_container_cluster_starmap_cluster_location" {
  value = google_container_cluster.starmap_cluster.location
}

output "google_container_cluster_starmap_cluster_endpoint" {
  value = google_container_cluster.starmap_cluster.endpoint
}

output "google_container_cluster_starmap_cluster_certificate" {
  value = google_container_cluster.starmap_cluster.master_auth[0].cluster_ca_certificate
}

output "google_compute_network_starmap_network_self_link" {
  value = google_compute_network.starmap_network.self_link
}

output "google_sql_database_instance_starmap_db_instance_name" {
  value = google_sql_database_instance.starmap_db_instance.name
}

output "google_sql_database_instance_starmap_db_instance_private_ip_address" {
  value = google_sql_database_instance.starmap_db_instance.private_ip_address
}

output "google_sql_database_instance_starmap_db_instance_public_ip_address" {
  value = google_sql_database_instance.starmap_db_instance.public_ip_address
}
