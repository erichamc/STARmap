resource "google_project_iam_member" "tfer--roles-002F-appengine-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-gcp-002D-gae-002D-service-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@gcp-gae-service.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/appengine.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-cloudbuild-002E-builds-002E-builderserviceAccount-003A-580111596307-0040-cloudbuild-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:580111596307@cloudbuild.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/cloudbuild.builds.builder"
}

resource "google_project_iam_member" "tfer--roles-002F-cloudbuild-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-gcp-002D-sa-002D-cloudbuild-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@gcp-sa-cloudbuild.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/cloudbuild.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-cloudfunctions-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-gcf-002D-admin-002D-robot-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@gcf-admin-robot.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/cloudfunctions.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-compute-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-compute-002D-system-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@compute-system.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/compute.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-container-002E-adminserviceAccount-003A-starmap-002D-manager-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-manager@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/container.admin"
}

resource "google_project_iam_member" "tfer--roles-002F-container-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-container-002D-engine-002D-robot-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@container-engine-robot.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/container.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-containerregistry-002E-ServiceAgentserviceAccount-003A-service-002D-580111596307-0040-containerregistry-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@containerregistry.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/containerregistry.ServiceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-dataflow-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-dataflow-002D-service-002D-producer-002D-prod-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@dataflow-service-producer-prod.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/dataflow.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-editorserviceAccount-003A-580111596307-002D-compute-0040-developer-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:580111596307-compute@developer.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/editor"
}

resource "google_project_iam_member" "tfer--roles-002F-editorserviceAccount-003A-580111596307-0040-cloudservices-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:580111596307@cloudservices.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/editor"
}

resource "google_project_iam_member" "tfer--roles-002F-editorserviceAccount-003A-service-002D-580111596307-0040-containerregistry-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@containerregistry.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/editor"
}

resource "google_project_iam_member" "tfer--roles-002F-editorserviceAccount-003A-starmap-002D-manager-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-manager@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/editor"
}

resource "google_project_iam_member" "tfer--roles-002F-iam-002E-serviceAccountUserserviceAccount-003A-starmap-002D-dev-002D-windows-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-dev-windows@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/iam.serviceAccountUser"
}

resource "google_project_iam_member" "tfer--roles-002F-iam-002E-serviceAccountUserserviceAccount-003A-starmap-002D-manager-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-manager@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/iam.serviceAccountUser"
}

resource "google_project_iam_member" "tfer--roles-002F-owneruser-003A-ailey-002E-crow-0040-gmail-002E-com" {
  member  = "user:ailey.crow@gmail.com"
  project = "starmap-251322"
  role    = "roles/owner"
}

resource "google_project_iam_member" "tfer--roles-002F-owneruser-003A-croat-0040-stanford-002E-edu" {
  member  = "user:croat@stanford.edu"
  project = "starmap-251322"
  role    = "roles/owner"
}

resource "google_project_iam_member" "tfer--roles-002F-owneruser-003A-erichamc-0040-gmail-002E-com" {
  member  = "user:erichamc@gmail.com"
  project = "starmap-251322"
  role    = "roles/owner"
}

resource "google_project_iam_member" "tfer--roles-002F-pubsub-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-gcp-002D-sa-002D-pubsub-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@gcp-sa-pubsub.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/pubsub.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-secretmanager-002E-secretAccessorserviceAccount-003A-starmap-002D-done-002D-file-002D-monitor-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-done-file-monitor@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/secretmanager.secretAccessor"
}

resource "google_project_iam_member" "tfer--roles-002F-servicenetworking-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-service-002D-networking-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@service-networking.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/servicenetworking.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-sourcerepo-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-sourcerepo-002D-service-002D-accounts-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@sourcerepo-service-accounts.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/sourcerepo.serviceAgent"
}

resource "google_project_iam_member" "tfer--roles-002F-storage-002E-adminuser-003A-croat-0040-stanford-002E-edu" {
  member  = "user:croat@stanford.edu"
  project = "starmap-251322"
  role    = "roles/storage.admin"
}

resource "google_project_iam_member" "tfer--roles-002F-storage-002E-adminuser-003A-richmanlabdeveloper-0040-gmail-002E-com" {
  member  = "user:richmanlabdeveloper@gmail.com"
  project = "starmap-251322"
  role    = "roles/storage.admin"
}

resource "google_project_iam_member" "tfer--roles-002F-storage-002E-adminuser-003A-starmap-002E-dev-0040-gmail-002E-com" {
  member  = "user:starmap.dev@gmail.com"
  project = "starmap-251322"
  role    = "roles/storage.admin"
}

resource "google_project_iam_member" "tfer--roles-002F-storage-002E-objectAdminserviceAccount-003A-starmap-002D-251322-0040-appspot-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-251322@appspot.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/storage.objectAdmin"
}

resource "google_project_iam_member" "tfer--roles-002F-storage-002E-objectAdminserviceAccount-003A-starmap-002D-dev-002D-windows-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-dev-windows@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/storage.objectAdmin"
}

resource "google_project_iam_member" "tfer--roles-002F-storage-002E-objectViewerserviceAccount-003A-starmap-002D-done-002D-file-002D-monitor-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:starmap-done-file-monitor@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/storage.objectViewer"
}

resource "google_project_iam_member" "tfer--roles-002F-viewerserviceAccount-003A-qualys-002D-cv-002D-iso-0040-starmap-002D-251322-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:qualys-cv-iso@starmap-251322.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/viewer"
}

resource "google_project_iam_member" "tfer--roles-002F-vieweruser-003A-richmanlabdeveloper-0040-gmail-002E-com" {
  member  = "user:richmanlabdeveloper@gmail.com"
  project = "starmap-251322"
  role    = "roles/viewer"
}

resource "google_project_iam_member" "tfer--roles-002F-vpcaccess-002E-serviceAgentserviceAccount-003A-service-002D-580111596307-0040-gcp-002D-sa-002D-vpcaccess-002E-iam-002E-gserviceaccount-002E-com" {
  member  = "serviceAccount:service-580111596307@gcp-sa-vpcaccess.iam.gserviceaccount.com"
  project = "starmap-251322"
  role    = "roles/vpcaccess.serviceAgent"
}
