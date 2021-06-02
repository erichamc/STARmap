resource "google_sql_database_instance" "tfer--starmap" {
  database_version = "MYSQL_5_7"
  name             = "starmap"
  project          = "starmap-251322"
  region           = "us-central1"

  settings {
    activation_policy = "ALWAYS"
    availability_type = "ZONAL"

    backup_configuration {
      backup_retention_settings {
        retained_backups = "7"
        retention_unit   = "COUNT"
      }

      binary_log_enabled             = "true"
      enabled                        = "true"
      location                       = "us"
      point_in_time_recovery_enabled = "false"
      start_time                     = "09:00"
      transaction_log_retention_days = "7"
    }

    crash_safe_replication = "false"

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

    disk_autoresize       = "true"
    disk_autoresize_limit = "0"
    disk_size             = "15"
    disk_type             = "PD_SSD"

    ip_configuration {
      authorized_networks {
        name  = "Chris Work"
        value = "171.65.93.102"
      }

      ipv4_enabled    = "true"
      private_network = "projects/starmap-251322/global/networks/default"
      require_ssl     = "false"
    }

    location_preference {
      zone = "us-central1-c"
    }

    maintenance_window {
      day  = "0"
      hour = "0"
    }

    pricing_plan     = "PER_USE"
    replication_type = "SYNCHRONOUS"
    tier             = "db-n1-standard-1"
  }
}
