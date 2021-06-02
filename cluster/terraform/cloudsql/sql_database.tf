resource "google_sql_database" "tfer--starmap-002D-information_schema" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = "starmap"
  name      = "information_schema"
  project   = "starmap-251322"
}

resource "google_sql_database" "tfer--starmap-002D-mysql" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = "starmap"
  name      = "mysql"
  project   = "starmap-251322"
}

resource "google_sql_database" "tfer--starmap-002D-performance_schema" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = "starmap"
  name      = "performance_schema"
  project   = "starmap-251322"
}

resource "google_sql_database" "tfer--starmap-002D-prod_20201204_starmap" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = "starmap"
  name      = "prod_20201204_starmap"
  project   = "starmap-251322"
}

resource "google_sql_database" "tfer--starmap-002D-prod_20210531_starmap" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = "starmap"
  name      = "prod_20210531_starmap"
  project   = "starmap-251322"
}

resource "google_sql_database" "tfer--starmap-002D-sys" {
  charset   = "utf8"
  collation = "utf8_general_ci"
  instance  = "starmap"
  name      = "sys"
  project   = "starmap-251322"
}
