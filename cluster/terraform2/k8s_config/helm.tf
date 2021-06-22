resource "helm_release" "daskhub" {
  name              = "daskhub"
  repository        = "https://helm.dask.org/"
  chart             = "daskhub"
  namespace         = kubernetes_namespace.starmap.metadata[0].name
  dependency_update = true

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
    value = "https://${data.terraform_remote_state.gke_cluster.outputs.google_dns_record_set_jhub_name}/hub/oauth_callback"
  }

  set {
    name  = "jupyterhub.proxy.service.loadBalancerIP"
    value = data.terraform_remote_state.gke_cluster.outputs.google_compute_address_jhub_address
  }

  set {
    name  = "jupyterhub.proxy.https.hosts"
    value = "{${data.terraform_remote_state.gke_cluster.outputs.google_dns_record_set_jhub_name}}"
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

  set {
    name  = "jupyterhub.hub.extraEnv.WORKER_TOKEN.valueFrom.secretKeyRef.name"
    value = module.common_secrets.name
  }

  set {
    name  = "jupyterhub.singleuser.extraEnv.WORKER_TOKEN.valueFrom.secretKeyRef.name"
    value = module.common_secrets.name
  }
}
