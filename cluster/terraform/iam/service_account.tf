resource "google_service_account" "tfer--100694137806046522395" {
  account_id   = "qualys-cv-iso"
  display_name = "qualys-cv-iso"
  project      = "starmap-251322"
}

resource "google_service_account" "tfer--103687928820465753425" {
  account_id   = "starmap-dev-windows"
  display_name = "starmap-dev-windows"
  project      = "starmap-251322"
}

resource "google_service_account" "tfer--105771386732824002917" {
  account_id   = "starmap-prod"
  description  = "User with access to production data."
  display_name = "starmap-prod"
  project      = "starmap-251322"
}

resource "google_service_account" "tfer--108984422159815835865" {
  account_id   = "starmap-manager"
  description  = "Manages starmap cluster resources"
  display_name = "starmap-manager"
  project      = "starmap-251322"
}

resource "google_service_account" "tfer--114718491329460038788" {
  account_id   = "starmap-done-file-monitor"
  description  = "Runs cloud function for monitoring done file creation."
  display_name = "starmap-done-file-monitor"
  project      = "starmap-251322"
}

resource "google_service_account" "tfer--114929405524302796167" {
  account_id   = "starmap-251322"
  display_name = "App Engine default service account"
  project      = "starmap-251322"
}

resource "google_service_account" "tfer--117002917258367686284" {
  account_id   = "starmap-dev"
  display_name = "starmap-dev"
  project      = "starmap-251322"
}
