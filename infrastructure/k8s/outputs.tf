output "starmap_image_tag" {
  value = var.starmap_image_tag
}

output "helm_release_daskhub_metadata_version" {
  value = helm_release.daskhub.metadata.0.version
}

output "helm_release_daskhub_metadata_app_version" {
  value = helm_release.daskhub.metadata.0.app_version
}

output "kubernetes_horizontal_pod_autoscaler_igneous_cpu_target_utilization" {
  value = kubernetes_horizontal_pod_autoscaler.igneous.spec.0.metric.0.resource.0.target.0.average_utilization
}


output "aws_sqs_queue_igneous_queue_id" {
  value = aws_sqs_queue.igneous_queue.id
}
