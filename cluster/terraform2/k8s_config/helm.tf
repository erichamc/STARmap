resource "helm_release" "daskhub" {
  name              = "daskhub"
  repository        = "https://helm.dask.org/"
  chart             = "daskhub"
  namespace         = kubernetes_namespace.starmap.metadata[0].name
  dependency_update = true
  depends_on        = [kubernetes_secret.common_secrets]

  values = [
    "${file("${path.module}/values.yaml")}"
  ]

  set {
    name  = "jupyterhub.hub.config.GitHubOAuthenticator.client_id"
    value = var.jhub_client_id
  }

  set {
    name  = "jupyterhub.hub.config.GitHubOAuthenticator.client_secret"
    value = var.jhub_client_secret
  }

  set {
    name  = "jupyterhub.hub.config.GitHubOAuthenticator.oauth_callback_url"
    value = "${var.jhub_url}/hub/oauth_callback"
  }

  set {
    name  = "jupyterhub.proxy.service.loadBalancerIP"
    value = data.terraform_remote_state.gke_cluster.outputs.google_compute_address_jhub_address
  }

  set {
    name  = "jupyterhub.proxy.secretToken"
    value = var.jhub_token
  }

  set {
    name  = "jupyterhub.hub.services.dask-gateway.apiToken"
    value = var.jhub_token
  }

  set {
    name  = "jupyterhub.singleuser.image.tag"
    value = var.starmap_image_tag
  }

  set {
    name  = "dask-gateway.gateway.auth.jupyterhub.apiToken"
    value = var.jhub_token
  }

  set {
    name  = "dask-gateway.gateway.backend.image.tag"
    value = var.starmap_image_tag
  }
}
