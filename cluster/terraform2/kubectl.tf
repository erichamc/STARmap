resource "null_resource" "configure_kubectl" {
  provisioner "local-exec" {
    command = "gcloud beta container clusters get-credentials ${var.cluster_name} --region ${var.cluster_zone} --project ${var.project}"
  }
  depends_on = [google_container_cluster.starmap_cluster]
}

resource "null_resource" "nvidia_daemonset" {
  provisioner "local-exec" {
    command = "kubectl apply -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml"
  }
  depends_on = [null_resource.configure_kubectl]
}

# Graceful shutdown, which makes this unnecessary, is in beta in k8s v1.21.
resource "null_resource" "node_termination_handler" {
  provisioner "local-exec" {
    command = "TEMPDIR=$(mktemp -d) && git clone https://github.com/GoogleCloudPlatform/k8s-node-termination-handler.git ${TEMPDIR} && kubectl apply -k ${TEMPDIR}/deploy"
  }
  depends_on = [null_resource.configure_kubectl]
}
