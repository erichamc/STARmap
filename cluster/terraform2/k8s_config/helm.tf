# resource "helm_release" "starchart" {
#   name              = "starchart"
#   chart             = "../starchart"
#   namespace         = "starmap"
#   dependency_update = true
#   create_namespace  = true

#   values = [
#     "${file("../starchart/values.yaml")}",
#     "${file("../starchart_prod.yaml")}",
#     "${file("../secrets.yaml")}",
#   ]

#   set {
#     name  = "runner.enabled"
#     value = var.runner_enabled
#   }

#   set {
#     name  = "daskhub.jupyterhub.singleuser.image.tag"
#     value = var.starmap_image_tag
#   }

#   set {
#     name  = "daskhub.dask-gateway.gateway.backend.image.tag"
#     value = var.starmap_image_tag
#   }

#   set {
#     name  = "frontend.image.tag"
#     value = var.starmap_image_tag
#   }

#   set {
#     name  = "runner.image.tag"
#     value = var.starmap_image_tag
#   }

#   set {
#     name  = "viewer.image.tag"
#     value = var.starmap_image_tag
#   }
# }
