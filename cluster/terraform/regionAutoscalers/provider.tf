provider "google" {
  project = "starmap-251322"
}

terraform {
	required_providers {
		google = {
	    version = "~> 3.70.0"
		}
  }
}
