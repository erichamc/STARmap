resource "random_password" "jhub_proxy_token" {
  length           = 64
  lower            = false
  upper            = false
  override_special = "abcdef"
}

resource "random_password" "api_token" {
  length           = 64
  lower            = false
  upper            = false
  override_special = "abcdef"
}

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
    name  = "jupyterhub.singleuser.extraEnv.GOOGLE_COMPUTE_PROJECT.value"
    value = var.project
  }

  set {
    name  = "jupyterhub.hub.config.GoogleOAuthenticator.client_id"
    value = var.google_client_id
  }

  set {
    name  = "jupyterhub.hub.config.GoogleOAuthenticator.client_secret"
    value = var.google_client_secret
  }

  set {
    name  = "jupyterhub.hub.config.GoogleOAuthenticator.oauth_callback_url"
    value = "https://${var.dns_jhub}/hub/oauth_callback"
  }

  set {
    name  = "jupyterhub.hub.config.GoogleOAuthenticator.admin_users"
    value = "{${join(",", var.admin_users)}}"
  }

  set {
    name = "jupyterhub.hub.config.GoogleOAuthenticator.allowed_users"
    # worker is a special user that runners use for authenticating with dask-gateway.
    value = "{${join(",", var.allowed_users)},worker}"
  }

  set {
    name  = "jupyterhub.proxy.service.loadBalancerIP"
    value = var.jhub_address
  }

  set {
    name  = "jupyterhub.proxy.https.hosts"
    value = "{${var.dns_jhub}}"
  }

  set {
    name  = "jupyterhub.proxy.secretToken"
    value = random_password.jhub_proxy_token.result
  }

  set {
    name  = "jupyterhub.hub.services.dask-gateway.apiToken"
    value = random_password.api_token.result
  }

  set {
    name  = "jupyterhub.singleuser.image.tag"
    value = var.starmap_image_tag
  }

  # TODO: Find a way to set this to readonly for non-admin users.
  set {
    name  = "jupyterhub.singleuser.storage.extraVolumes[0].secret.secretName"
    value = kubernetes_secret.gcs_readwrite.metadata[0].name
  }

  set {
    name  = "dask-gateway.gateway.auth.jupyterhub.apiToken"
    value = random_password.api_token.result
  }

  set {
    name  = "dask-gateway.gateway.backend.image.tag"
    value = var.starmap_image_tag
  }
}
