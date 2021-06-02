resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-26d168f7-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-l-26d168f7"
  name               = "gke-starmap-prod-202-jhub-user-pool-l-26d168f7-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-l-044b8a6c"
    name              = ""
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-4f9a60f3-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-l-4f9a60f3"
  name               = "gke-starmap-prod-202-jhub-user-pool-l-4f9a60f3-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-l-376ab70a"
    name              = ""
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-899c11db-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-l-899c11db"
  name               = "gke-starmap-prod-202-jhub-user-pool-l-899c11db-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-l-20b23396"
    name              = ""
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-8bdfd443-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-l-8bdfd443"
  name               = "gke-starmap-prod-202-jhub-user-pool-l-8bdfd443-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-l-1727fb6b"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-c7024e6b-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-l-c7024e6b"
  name               = "gke-starmap-prod-202-jhub-user-pool-l-c7024e6b-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-l-8c684bd5"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-l-002D-d3bf942f-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-l-d3bf942f"
  name               = "gke-starmap-prod-202-jhub-user-pool-l-d3bf942f-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-l-27094667"
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-12fdc89f-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-s-12fdc89f"
  name               = "gke-starmap-prod-202-jhub-user-pool-s-12fdc89f-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-s-c4301796"
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-48842a4f-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-s-48842a4f"
  name               = "gke-starmap-prod-202-jhub-user-pool-s-48842a4f-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-s-759e1b94"
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-s-002D-e2222ce0-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-s-e2222ce0"
  name               = "gke-starmap-prod-202-jhub-user-pool-s-e2222ce0-grp"
  project            = "starmap-251322"
  target_size        = "1"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-s-ae2c8307"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-06cf06e5-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-x-06cf06e5"
  name               = "gke-starmap-prod-202-jhub-user-pool-x-06cf06e5-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-x-fc2102ec"
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-0aead0fe-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-x-0aead0fe"
  name               = "gke-starmap-prod-202-jhub-user-pool-x-0aead0fe-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-x-eb639081"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-11175529-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-x-11175529"
  name               = "gke-starmap-prod-202-jhub-user-pool-x-11175529-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-x-4ecc57fb"
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-84ce9eae-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-x-84ce9eae"
  name               = "gke-starmap-prod-202-jhub-user-pool-x-84ce9eae-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-x-2f971536"
    name              = ""
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-b1c3d8bc-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-x-b1c3d8bc"
  name               = "gke-starmap-prod-202-jhub-user-pool-x-b1c3d8bc-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-x-cb8149ba"
    name              = ""
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-202-002D-jhub-002D-user-002D-pool-002D-x-002D-fdbe372f-002D-grp" {
  base_instance_name = "gke-starmap-prod-202-jhub-user-pool-x-fdbe372f"
  name               = "gke-starmap-prod-202-jhub-user-pool-x-fdbe372f-grp"
  project            = "starmap-251322"
  target_size        = "0"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-202-jhub-user-pool-x-1beb9748"
    name              = ""
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-0be4c533-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-manager-pool-0be4c533"
  name               = "gke-starmap-prod-2020100-manager-pool-0be4c533-grp"
  project            = "starmap-251322"
  target_size        = "1"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-manager-pool-69818ce4"
    name              = ""
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-53b60a23-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-manager-pool-53b60a23"
  name               = "gke-starmap-prod-2020100-manager-pool-53b60a23-grp"
  project            = "starmap-251322"
  target_size        = "2"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-manager-pool-0eb90301"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-manager-002D-pool-002D-954b7b00-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-manager-pool-954b7b00"
  name               = "gke-starmap-prod-2020100-manager-pool-954b7b00-grp"
  project            = "starmap-251322"
  target_size        = "2"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-manager-pool-f5bef71b"
    name              = ""
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-43eaa0bf-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf"
  name               = "gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf-grp"
  project            = "starmap-251322"
  target_size        = "22"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-wrkr-cpu-sm2-43eaa0bf"
    name              = ""
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d48c8c22-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22"
  name               = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22-grp"
  project            = "starmap-251322"
  target_size        = "21"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-wrkr-cpu-sm2-d48c8c22"
    name              = ""
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-cpu-002D-sm2-002D-d651c213-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213"
  name               = "gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213-grp"
  project            = "starmap-251322"
  target_size        = "22"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-wrkr-cpu-sm2-d651c213"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-83116b5c-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c"
  name               = "gke-starmap-prod-2020100-wrkr-gpu-big-83116b5c-grp"
  project            = "starmap-251322"
  target_size        = "43"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-wrkr-gpu-big-0b1671d0"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-a8e30b1a-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a"
  name               = "gke-starmap-prod-2020100-wrkr-gpu-big-a8e30b1a-grp"
  project            = "starmap-251322"
  target_size        = "14"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-wrkr-gpu-big-700cd917"
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-2020100-002D-wrkr-002D-gpu-002D-big-002D-fd5f89de-002D-grp" {
  base_instance_name = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de"
  name               = "gke-starmap-prod-2020100-wrkr-gpu-big-fd5f89de-grp"
  project            = "starmap-251322"
  target_size        = "28"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-2020100-wrkr-gpu-big-9d6f2fb3"
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-igneous2-002D-b4a1fc2b-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-igneous2-b4a1fc2b"
  name               = "gke-starmap-prod-20201008-igneous2-b4a1fc2b-grp"
  project            = "starmap-251322"
  target_size        = "1"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-igneous2-b4a1fc2b"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-5876772e-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-wrkr-gpu-5876772e"
  name               = "gke-starmap-prod-20201008-wrkr-gpu-5876772e-grp"
  project            = "starmap-251322"
  target_size        = "13"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-wrkr-gpu-15940934"
  }

  zone = "us-central1-f"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-6a10eb2d-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d"
  name               = "gke-starmap-prod-20201008-wrkr-gpu-6a10eb2d-grp"
  project            = "starmap-251322"
  target_size        = "10"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-wrkr-gpu-d7434b52"
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-gpu-002D-f04c8cbd-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd"
  name               = "gke-starmap-prod-20201008-wrkr-gpu-f04c8cbd-grp"
  project            = "starmap-251322"
  target_size        = "5"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-wrkr-gpu-d171fa1e"
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-0705843d-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-wrkr-stitch-0705843d"
  name               = "gke-starmap-prod-20201008-wrkr-stitch-0705843d-grp"
  project            = "starmap-251322"
  target_size        = "1"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-wrkr-stitch-3cc8e1f4"
    name              = ""
  }

  zone = "us-central1-b"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-073e8e44-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-wrkr-stitch-073e8e44"
  name               = "gke-starmap-prod-20201008-wrkr-stitch-073e8e44-grp"
  project            = "starmap-251322"
  target_size        = "2"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-wrkr-stitch-ef832712"
  }

  zone = "us-central1-a"
}

resource "google_compute_instance_group_manager" "tfer--gke-002D-starmap-002D-prod-002D-20201008-002D-wrkr-002D-stitch-002D-f5015aae-002D-grp" {
  base_instance_name = "gke-starmap-prod-20201008-wrkr-stitch-f5015aae"
  name               = "gke-starmap-prod-20201008-wrkr-stitch-f5015aae-grp"
  project            = "starmap-251322"
  target_size        = "3"

  update_policy {
    max_surge_fixed         = "1"
    max_surge_percent       = "0"
    max_unavailable_fixed   = "1"
    max_unavailable_percent = "0"
    min_ready_sec           = "0"
    minimal_action          = "REPLACE"
    replacement_method      = "SUBSTITUTE"
    type                    = "OPPORTUNISTIC"
  }

  version {
    instance_template = "https://www.googleapis.com/compute/v1/projects/starmap-251322/global/instanceTemplates/gke-starmap-prod-20201008-wrkr-stitch-6da2348e"
  }

  zone = "us-central1-f"
}
