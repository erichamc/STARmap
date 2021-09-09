# Install necessary NVIDIA tools on each node.
data "http" "nvidia_daemonset_yaml" {
  url = "https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml"
}
resource "kubectl_manifest" "nvidia_daemonset" {
  yaml_body = data.http.nvidia_daemonset_yaml.body
}
