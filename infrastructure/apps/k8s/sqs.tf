resource "aws_sqs_queue" "igneous_queue" {
  name                       = "starmap-igneous-${var.cluster_name}"
  visibility_timeout_seconds = 120
}
