# Install necessary NVIDIA tools on each node.
data "http" "nvidia_daemonset_yaml" {
  url = "https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml"
}
resource "kubectl_manifest" "nvidia_daemonset" {
  yaml_body = data.http.nvidia_daemonset_yaml.body
}

# Need node termination handler, until K8s v1.22 supported by dask gateway.
# https://issuetracker.google.com/issues/204415098

resource "null_resource" "k8s_creds" {
  provisioner "local-exec" {
    command = "gcloud beta container clusters get-credentials ${var.cluster_name} --region ${var.cluster_region} --project ${var.project}"
  }
}

resource "null_resource" "node_termination_handler" {
  provisioner "local-exec" {
    command = "TEMPDIR=$(mktemp -d) && git clone https://github.com/GoogleCloudPlatform/k8s-node-termination-handler.git $TEMPDIR && kubectl apply -k $TEMPDIR/deploy"
  }
  triggers = {
    k8s_creds = null_resource.k8s_creds.id
  }
}
