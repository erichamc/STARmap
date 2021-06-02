resource "google_storage_notification" "tfer--starmap-002D-prod-002F-cloud-002D-functions-002D-starmap-002D-251322-002D-a785ca08c24381208-002D-tp" {
  bucket         = "starmap-prod"
  payload_format = "JSON_API_V1"
  topic          = "//pubsub.googleapis.com/projects/a785ca08c24381208-tp/topics/cloud-functions-w4tc6afgciattdpw3zzskftg64"
}
