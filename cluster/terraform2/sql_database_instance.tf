resource "random_id" "suffix" {
  byte_length = 5
}

resource "google_sql_database_instance" "starmap_db_instance" {
  # Names cannot be reused for 7-10 days after deleting, so make each attempt unique.
  name                = "${var.cluster_name}-${random_id.suffix.hex}"
  region              = var.cluster_region
  database_version    = "MYSQL_5_7"
  deletion_protection = true

  settings {
    activation_policy = "ALWAYS"
    availability_type = "REGIONAL"

    ip_configuration {
      dynamic "authorized_networks" {
        for_each = var.db_authorized_networks
        content {
          name  = authorized_networks.value.name
          value = authorized_networks.value.value
        }
      }
      ipv4_enabled    = true
      private_network = google_compute_network.starmap_network.id
      require_ssl     = false
    }

    location_preference {
      zone = var.cluster_zone
    }

    # maintenance_window {
    #   hour = "0"
    # }

    tier = "db-n1-standard-1"

    backup_configuration {
      # backup_retention_settings {
      #   retained_backups = "7"
      #   retention_unit   = "COUNT"
      # }

      binary_log_enabled = true
      enabled            = true
      # location                       = "us"
      # point_in_time_recovery_enabled = "false"
      # start_time                     = "09:00"
      # transaction_log_retention_days = "7"
    }

    # Database flags required by DataJoint
    database_flags {
      name  = "innodb_file_per_table"
      value = "on"
    }

    database_flags {
      name  = "innodb_lock_wait_timeout"
      value = "600"
    }

    database_flags {
      name  = "innodb_log_buffer_size"
      value = "8388608"
    }

    database_flags {
      name  = "innodb_log_file_size"
      value = "2147483648"
    }

    database_flags {
      name  = "innodb_rollback_on_timeout"
      value = "on"
    }

    database_flags {
      name  = "innodb_stats_on_metadata"
      value = "off"
    }

    database_flags {
      name  = "interactive_timeout"
      value = "86400"
    }

    database_flags {
      name  = "lock_wait_timeout"
      value = "600"
    }

    database_flags {
      name  = "max_allowed_packet"
      value = "536870912"
    }

    database_flags {
      name  = "net_read_timeout"
      value = "3600"
    }

    database_flags {
      name  = "net_write_timeout"
      value = "3600"
    }

    database_flags {
      name  = "sql_mode"
      value = "STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION,ONLY_FULL_GROUP_BY"
    }

    database_flags {
      name  = "wait_timeout"
      value = "86400"
    }

  }

  depends_on = [google_service_networking_connection.private_vpc_connection]
}
